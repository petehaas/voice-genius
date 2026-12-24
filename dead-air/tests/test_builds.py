import pytest

from agent import BUILDS


@pytest.mark.parametrize("build", BUILDS)
async def test_both_builds_start_with_the_same_stopwatch(build, monkeypatch):
    monkeypatch.setenv("LIVEKIT_API_KEY", "test-key-that-is-long-enough-to-sign-with")
    monkeypatch.setenv(
        "LIVEKIT_API_SECRET", "test-key-that-is-long-enough-to-sign-with"
    )
    session = BUILDS[build]()
    assert session.vad.model == "silero"
    # LiveKit ignores its own default stopwatch for speech-to-speech models.
    assert not session._using_default_vad
