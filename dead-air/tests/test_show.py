import aiohttp
from livekit.agents import (
    AgentStateChangedEvent,
    ConversationItemAddedEvent,
    UserStateChangedEvent,
)
from livekit.agents.llm import ChatMessage

from meter import Meter
from show import Show
from studio import Studio


class FakeSession:
    def __init__(self):
        self.handlers = {}
        self.llm = None

    def on(self, name, handler):
        self.handlers[name] = handler


def test_scores_a_real_exchange_of_livekit_events():
    session = FakeSession()
    show = Show(session, Meter(), Studio())
    show.meter.start(1000)

    you = session.handlers["user_state_changed"]
    cohost = session.handlers["agent_state_changed"]
    message = session.handlers["conversation_item_added"]

    you(
        UserStateChangedEvent(
            old_state="listening", new_state="speaking", speech_timestamp=1000
        )
    )
    you(
        UserStateChangedEvent(
            old_state="speaking", new_state="listening", speech_timestamp=1004
        )
    )
    cohost(
        AgentStateChangedEvent(
            old_state="listening", new_state="thinking", created_at=1004.6
        )
    )
    cohost(
        AgentStateChangedEvent(
            old_state="thinking", new_state="speaking", created_at=1005.5
        )
    )
    message(
        ConversationItemAddedEvent(
            item=ChatMessage(
                role="user", content=["hi"], metrics={"end_of_turn_delay": 0.6}
            )
        )
    )
    message(
        ConversationItemAddedEvent(
            item=ChatMessage(
                role="assistant",
                content=["hello"],
                metrics={
                    "llm_node_ttft": 0.5,
                    "tts_node_ttfb": 0.3,
                    "e2e_latency": 1.5,
                },
            )
        )
    )

    state = show.state(1006)
    assert state["talking"] == ["cohost"]
    assert state["longest_silence"] == 1.5
    assert state["dead_air"]["cohost"] == 0.5
    assert state["reply_time"] == 1.5
    assert list(state["legs"].values()) == [0.6, 0.5, 0.3]


async def test_the_studio_serves_the_page_and_live_updates(unused_tcp_port):
    studio = Studio()
    await studio.open(unused_tcp_port)
    try:
        async with aiohttp.ClientSession() as http:
            async with http.get(f"http://127.0.0.1:{unused_tcp_port}/") as page:
                assert "Dead Air" in await page.text()
            async with http.ws_connect(
                f"http://127.0.0.1:{unused_tcp_port}/live"
            ) as live:
                await live.receive()
                await studio.show({"listeners": 7})
                assert (await live.receive_json()) == {"listeners": 7}
    finally:
        await studio.close()
