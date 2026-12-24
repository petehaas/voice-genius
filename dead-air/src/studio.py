"""A small local web page that shows the on-air meter while you talk."""

import asyncio
import errno
import json
from pathlib import Path

from aiohttp import ClientError, ClientSession, ClientTimeout, web

PAGE = Path(__file__).with_name("studio.html")
PORT = 8420
# Web pages can't send this header to another site, so only a new show can use it.
HANDOVER = {"X-Dead-Air": "handover"}


class Studio:
    def __init__(self) -> None:
        self._viewers: set[web.WebSocketResponse] = set()
        self._latest = "{}"
        self._runner: web.AppRunner | None = None
        self.closed = asyncio.Event()

    async def open(self, port: int = PORT) -> None:
        app = web.Application()
        app.router.add_get("/", self._page)
        app.router.add_get("/live", self._live)
        app.router.add_post("/handover", self._hand_over)
        self._runner = web.AppRunner(app, access_log=None, shutdown_timeout=1)
        await self._runner.setup()
        try:
            await self._listen(port)
        except OSError as error:
            if error.errno != errno.EADDRINUSE:
                raise
            await self._take_over(port)
        print(f"\n  Studio open: http://localhost:{port}\n", flush=True)

    async def _listen(self, port: int) -> None:
        site = web.TCPSite(self._runner, "127.0.0.1", port)
        try:
            await site.start()
        except OSError:
            await site.stop()
            raise

    async def _take_over(self, port: int) -> None:
        """Ask the show that has the studio, such as a rehearsal, to leave."""
        try:
            async with ClientSession(timeout=ClientTimeout(total=2)) as http:
                url = f"http://127.0.0.1:{port}/handover"
                async with http.post(url, headers=HANDOVER) as reply:
                    accepted = reply.status == 202
        except (ClientError, TimeoutError):
            accepted = False

        for _ in range(50 if accepted else 0):
            await asyncio.sleep(0.1)
            try:
                return await self._listen(port)
            except OSError as error:
                if error.errno != errno.EADDRINUSE:
                    raise
        await self._runner.cleanup()
        raise RuntimeError(
            f"Something else is using port {port}. If a show or rehearsal is running "
            "in another terminal window, press Ctrl+C there and try again."
        )

    async def close(self) -> None:
        self.closed.set()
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

    async def _hand_over(self, request: web.Request) -> web.Response:
        if request.headers.get("X-Dead-Air") != HANDOVER["X-Dead-Air"]:
            raise web.HTTPForbidden
        # Answer first, then close. The open page reconnects to the new show.
        self._closing = asyncio.create_task(self.close())
        return web.Response(status=202)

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
