import asyncio
import socket

import pytest
from aiohttp import ClientSession

from studio import Studio


@pytest.fixture
def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


async def test_a_new_show_takes_the_studio_from_a_rehearsal(port):
    rehearsal, live = Studio(), Studio()
    await rehearsal.open(port)
    async with ClientSession() as browser:
        page = await browser.ws_connect(f"http://127.0.0.1:{port}/live")
        await page.receive()

        await live.open(port)
        await asyncio.wait_for(rehearsal.closed.wait(), 1)
        await live.show({"listeners": 7})

        page = await browser.ws_connect(f"http://127.0.0.1:{port}/live")
        assert await page.receive_json() == {"listeners": 7}
        await page.close()
    await live.close()


async def test_another_web_page_cannot_close_the_studio(port):
    studio = Studio()
    await studio.open(port)
    async with ClientSession() as browser:
        reply = await browser.post(f"http://127.0.0.1:{port}/handover")
        assert reply.status == 403
    assert not studio.closed.is_set()
    await studio.close()


async def test_a_port_used_by_another_program_gets_a_clear_message(port):
    server = await asyncio.start_server(lambda _, w: w.close(), "127.0.0.1", port)
    with pytest.raises(RuntimeError, match="Ctrl"):
        await Studio().open(port)
    server.close()
