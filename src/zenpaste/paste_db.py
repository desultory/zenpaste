from asyncio import Lock
from sqlite3 import connect as plain_connect
from hashlib import blake2b
from secrets import token_urlsafe

from aiosqlite import connect
from zenlib.logging import loggify


def with_conn(func):
    """Decorator to manage database connection for async functions."""

    async def wrapper(self, *args, **kwargs):
        async with connect(self.db_path) as conn:
            resp =  await func(self, conn, *args, **kwargs)
            await conn.commit()
            return resp

    return wrapper


@loggify
class PasteDB:
    def __init__(self, db_path: str = "zenpaste.db"):
        self.db_path = db_path
        self.init_db()
        self.write_lock = Lock()

    def init_db(self):
        """Initialize the SQLite database and create the pastes table if it doesn't exist.
        Uses a plain SQLite connection for initialization to avoid async context issues.
        """
        with plain_connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS pastes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    path TEXT UNIQUE,
                    content TEXT NOT NULL,
                    b2sum TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.commit()
            self.pastes = [row[0] for row in cursor.execute("SELECT path FROM pastes").fetchall() if row]
            cursor.close()

    @with_conn
    async def get_hash_match(self, conn, content_hash: str):
        """ Checks if a paste with the given hash exists in the database.
        If so, returns its path; otherwise, returns None.
        """
        async with conn.execute(
            "SELECT path FROM pastes WHERE b2sum = ?", (content_hash,)
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                path = row[0]
                self.logger.debug(f"[{path}] Found existing paste with hash: {content_hash}")
                return path

    @with_conn
    async def get_paste(self, conn, path: str):
        """Retrieve a paste by its path."""
        async with conn.execute(
            "SELECT content FROM pastes WHERE path = ?", (path,)
        ) as cursor:
            row = await cursor.fetchone()
            if row:
                return row[0]
            self.logger.debug(f"[{path}] Paste not found.")

    async def generate_path(self, length: int = 6) -> str:
        """Generate a unique path for a new paste."""
        while True:
            path = token_urlsafe(length)[:length]
            if path not in self.pastes:
                return path

    @with_conn
    async def add_paste(self, conn, content: str, path: str = None):
        """Add a new paste to the database."""
        if path in self.pastes:
            self.logger.debug(f"[{path}] Paste already exists.")
            return path

        content_hash = blake2b(bytes(content)).hexdigest()
        async with self.write_lock:
            if path := await self.get_hash_match(content_hash):
                return path

            path = await self.generate_path() if path is None else path

            await conn.execute(
                "INSERT INTO pastes (path, content, b2sum) VALUES (?, ?, ?)", (path, content, content_hash)
            )
            self.logger.info(f"Added new paste with path: {path}")
            self.pastes.append(path)

        return path
