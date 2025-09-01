from mimetypes import guess_type

from aiohttp import web
from aiohttp.web import Application, Response
from zenlib.logging import loggify

from .paste_db import PasteDB


@loggify
class PasteServer:
    def __init__(self, db_path: str = "zenpaste.db"):
        self.db = PasteDB(db_path, logger=self.logger)
        self.app = Application()
        self.app.router.add_get("/pastes", self.handle_get_pastes)
        self.app.router.add_post("/paste", self.handle_paste)
        self.app.router.add_get("/paste/{paste_id}", self.handle_get_paste)

    async def handle_paste(self, request: web.Request) -> Response:
        text = await request.read()
        self.logger.debug(f"Received paste request with text: {text}")
        if not text:
            return web.Response(text="No content provided", status=400)

        paste_id = await self.db.add_paste(text)
        return web.Response(text=paste_id, status=201)

    async def handle_get_paste(self, request: web.Request) -> Response:
        paste_id = request.match_info.get("paste_id")
        self.logger.debug(f"Fetching paste with ID: {paste_id}")
        paste = await self.db.get_paste(paste_id)
        if paste is None:
            return web.Response(text="Paste not found", status=404)
        mime_type, _ = guess_type(paste)
        return web.Response(body=paste, status=200, content_type=mime_type or "text/plain")


    async def handle_get_pastes(self, request: web.Request) -> Response:
        return web.json_response(self.db.pastes)

    def start(self):
        self.logger.info("Starting ZenPaste server...")
        web.run_app(self.app, host="0.0.0.0", port=8181)
