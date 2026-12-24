import pytest
from livekit.agents import ConversationItemAddedEvent
from livekit.agents.inference import OverlappingSpeechEvent
from livekit.agents.llm import ChatMessage
from test_show import FakeSession

from agent import MANNERS, pipeline
from meter import Meter
from show import Show
from studio import Studio


@pytest.mark.parametrize("manners", MANNERS)
async def test_livekit_accepts_the_manners(manners, monkeypatch):
    for name in ("LIVEKIT_API_KEY", "LIVEKIT_API_SECRET"):
        monkeypatch.setenv(name, "test-key-that-is-long-enough-to-sign-with")
    interruption = pipeline(manners).options.interruption
    assert interruption["mode"] == ("adaptive" if manners == "polite" else "vad")
    assert interruption["resume_false_interruption"] == (manners == "polite")


def test_counts_who_gave_way():
    session = FakeSession()
    show = Show(session, Meter(), Studio())
    overlap = session.handlers["overlapping_speech"]
    message = session.handlers["conversation_item_added"]

    overlap(OverlappingSpeechEvent(is_interruption=False))  # "uh-huh"
    overlap(OverlappingSpeechEvent(is_interruption=True))  # "hold on"
    overlap(OverlappingSpeechEvent(is_interruption=False, agent_ended=True))
    message(
        ConversationItemAddedEvent(
            item=ChatMessage(role="assistant", content=["And so"], interrupted=True)
        )
    )

    state = show.state(0)
    assert state["kept_going"] == 1
    assert state["stopped_for_you"] == 1
