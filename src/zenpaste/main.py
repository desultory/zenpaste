#!/usr/bin/python3

from zenpaste import PasteServer

def main():
    app = PasteServer()
    app.logger.setLevel("DEBUG")
    app.start()

if __name__ == "__main__":
    main()
