"""Breaks things on purpose. No account or network needed: the brain is scripted."""

import json

from livekit.agents import AgentSession, APIConnectionError, llm

from agent import CoHost
from jukebox import Jukebox


class ScriptedBrain(llm.LLM):
    """Asks for the songs, then repeats whatever the jukebox told it."""

    def __init__(self, songs=(), broken=False):
        super().__init__()
        self.songs = songs
        self.broken = broken

    def chat(self, *, chat_ctx, tools=None, conn_options, **_):
        return ScriptedReply(
            self, chat_ctx=chat_ctx, tools=tools or [], conn_options=conn_options
        )


class ScriptedReply(llm.LLMStream):
    async def _run(self):
        if self._llm.broken:
            raise APIConnectionError("unplugged", retryable=False)
        last = self._chat_ctx.items[-1]
        if last.type == "function_call_output":
            delta = llm.ChoiceDelta(role="assistant", content=last.output)
        elif self._llm.songs:
            call = llm.FunctionToolCall(
                name="queue_songs",
                arguments=json.dumps({"songs": self._llm.songs}),
                call_id="1",
            )
            delta = llm.ChoiceDelta(role="assistant", tool_calls=[call])
        else:
            delta = llm.ChoiceDelta(role="assistant", content="Still here.")
        self._event_ch.send_nowait(llm.ChatChunk(id="1", delta=delta))


async def ask(brain, jukebox=None, patience=1.0):
    async with AgentSession(llm=brain) as session:
        await session.start(CoHost(jukebox or Jukebox(seconds=0), patience))
        return await session.run(user_input="Both of them, please.")


async def test_both_songs_make_it_into_the_queue():
    jukebox = Jukebox(seconds=0)
    result = await ask(ScriptedBrain(["Moon River", "Blue Moon"]), jukebox)
    assert jukebox.queue == ["Moon River", "Blue Moon"]
    result.expect.contains_function_call_output(is_error=False)


async def test_a_jammed_jukebox_is_reported_and_queues_nothing():
    jukebox = Jukebox(seconds=0, jammed=True)
    result = await ask(ScriptedBrain(["Moon River"]), jukebox)
    assert jukebox.queue == []
    result.expect.contains_function_call_output(is_error=True)


async def test_a_slow_jukebox_does_not_hold_up_the_show():
    jukebox = Jukebox(seconds=30)
    result = await ask(ScriptedBrain(["Moon River"]), jukebox, patience=0.1)
    assert jukebox.queue == []
    result.expect.contains_function_call_output(is_error=True)


async def test_the_backup_brain_answers_when_the_first_one_fails():
    brain = llm.FallbackAdapter([ScriptedBrain(broken=True), ScriptedBrain()])
    changes = []
    brain.on("llm_availability_changed", changes.append)
    result = await ask(brain)
    message = result.expect.next_event().is_message(role="assistant")
    assert message.event().item.text_content == "Still here."
    assert [change.available for change in changes] == [False]
