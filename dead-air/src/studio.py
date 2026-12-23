"""A small local web page that shows the on-air meter while you talk."""

import json
from pathlib import Path

from aiohttp import web

PAGE = Path(__file__).with_name("studio.html")
PORT = 8420


class Studio:
    def __init__(self) -> None:
        self._viewers: set[web.WebSocketResponse] = set()
        self._latest = "{}"
        self._runner: web.AppRunner | None = None

    async def open(self, port: int = PORT) -> None:
        app = web.Application()
        app.router.add_get("/", self._page)
        app.router.add_get("/live", self._live)
        self._runner = web.AppRunner(app, access_log=None, shutdown_timeout=1)
        await self._runner.setup()
        await web.TCPSite(self._runner, "127.0.0.1", port).start()
        print(f"\n  Studio open: http://localhost:{port}\n", flush=True)

    async def close(self) -> None:
        for viewer in list(self._viewers):
            await viewer.close()
        if self._runner:
            await self._runner.cleanup()

    async def show(self, state: dict) -> None:
        self._latest = json.dumps(state)
        for viewer in list(self._viewers):
            try:
                await viewer.send_str(self._latest)
            except ConnectionError:
                self._viewers.discard(viewer)

    async def _page(self, _: web.Request) -> web.FileResponse:
        return web.FileResponse(PAGE)

    async def _live(self, request: web.Request) -> web.WebSocketResponse:
        viewer = web.WebSocketResponse(heartbeat=20)
        await viewer.prepare(request)
        self._viewers.add(viewer)
        try:
            await viewer.send_str(self._latest)
            async for _ in viewer:
                pass
        finally:
            self._viewers.discard(viewer)
        return viewer
