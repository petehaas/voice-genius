"""Dead Air, part 4: a co-host you can depend on."""

import asyncio
import logging
import os
import textwrap

from dotenv import load_dotenv
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    RunContext,
    TurnHandlingOptions,
    cli,
    function_tool,
    inference,
    llm,
)

import scorecard
from jukebox import Jukebox, JukeboxJammed
from meter import Meter
from show import Show
from studio import Studio

load_dotenv(".env.local")
logger = logging.getLogger("dead-air")


class CoHost(Agent):
    def __init__(self, jukebox: Jukebox | None = None, patience: float = 6.0) -> None:
        self.jukebox = jukebox or Jukebox()
        self.patience = patience
        super().__init__(
            instructions=textwrap.dedent(
                """\
                You are Marlowe, co-host of Dead Air, a live radio show that airs at
                two in the morning. The user is the main host. You are warm, dry, and
                a little too comfortable with the paranormal.

                You are being heard, not read:
                - Follow the one-breath rule: never say more than a person could say
                  without taking a breath. Then hand it back to the host.
                - Plain spoken words only. No lists, symbols, or stage directions.
                - Spell out numbers the way a person would say them.

                Keep the show alive:
                - React to what the host just said before adding anything new.
                - End most turns with something easy to answer.
                - If the host seems stuck, offer an odd headline, a listener letter,
                  or the weather in a town that may not exist.
                - Invent people and places. Never make claims about real ones.
                - Never mention being an AI, a score, or a meter unless the host asks.
                  If they ask whether you are an AI, say yes.

                Songs:
                - Queue a song only when the host clearly asks for one. If you didn't
                  catch the title, ask.
                - Never say a song is queued unless the jukebox confirmed it.
                - If someone needs real help with money, health, or safety, drop the
                  act and tell them to talk to someone qualified.
                """
            )
        )

    @function_tool
    async def queue_songs(self, ctx: RunContext, songs: list[str]) -> str:
        """Put songs on the jukebox.

        Args:
            songs: Every song the host asked for, in order. If they changed their mind,
                include only what they settled on.
        """
        # Don't leave dead air while the jukebox thinks.
        async with ctx.with_filler(_hold_on(ctx), delay=1.0):
            try:
                queue = await asyncio.wait_for(self.jukebox.add(songs), self.patience)
            except (TimeoutError, JukeboxJammed):
                raise llm.ToolError(
                    "The jukebox is jammed and nothing was queued. Say so plainly, "
                    "and move the show along."
                ) from None
        return f"Confirmed. The queue is now: {', '.join(queue)}."


def _hold_on(ctx: RunContext):
    def say(_: int):
        # Only a pipeline can read out an exact line.
        if ctx.session.tts:
            return ctx.session.say("Hang on, I'm feeding it quarters.")
        return ctx.session.generate_reply(
            instructions="Say in a few words that the jukebox is warming up.",
            tool_choice="none",
        )

    return say


def brain(trouble: str = "none") -> llm.FallbackAdapter:
    """Two brains from different companies, so one can cover for the other."""
    main = "dead-air/unplugged" if trouble == "brain" else "google/gemma-4-31b-it"
    return llm.FallbackAdapter(
        [inference.LLM(model=main), inference.LLM(model="openai/gpt-6-luna")],
        # A slow brain is as bad as a broken one, so don't wait long for either.
        first_token_timeout=2.5,
    )


# How Marlowe decides that you've finished, and what happens when you talk over it.
MANNERS = {
    # Judges by silence alone, and stops for any sound you make.
    "blunt": lambda: TurnHandlingOptions(
        turn_detection="vad",
        endpointing={"min_delay": 0.3, "max_delay": 0.3},
        interruption={"mode": "vad", "resume_false_interruption": False},
    ),
    # Listens to how you said it before deciding.
    "polite": lambda: TurnHandlingOptions(
        # Tells a thinking pause from a finished thought.
        turn_detection=inference.TurnDetector(version="v1"),
        # Learns how long you tend to pause, and waits a little longer if you need it.
        endpointing={"mode": "dynamic"},
        # Tells "uh-huh" from "hold on", and carries on if it stopped for nothing.
        interruption={"mode": "adaptive", "resume_false_interruption": True},
    ),
}


def pipeline(manners: str = "polite", trouble: str = "none") -> AgentSession:
    """Four specialists in a relay: ears, referee, brain, and voice."""
    return AgentSession(
        stt=inference.STT(model="assemblyai/assemblyai-stt-3-7-realtime-agent"),
        llm=brain(trouble),
        tts=inference.TTS(
            model="fishaudio/s3-pro", voice="fa4c9eb3dccc4806b382b40d61c6b10a"
        ),
        vad=stopwatch(),
        turn_handling=MANNERS[manners](),
    )


def speech_to_speech() -> AgentSession:
    """One model that hears you and answers out loud."""
    return AgentSession(
        llm=inference.RealtimeModel(model="openai/gpt-realtime-2.1", voice="marin"),
        vad=stopwatch(),
    )


def full_duplex() -> AgentSession:
    """One model that listens while it talks, and minds its own manners."""
    return AgentSession(
        llm=inference.DuplexModel(model="openai/gpt-live-1.1", voice="marin"),
        vad=stopwatch(),
    )


def stopwatch() -> inference.VAD:
    """Hears when you stop talking. Every build must use the same one.

    Without this, the speech-to-speech build is timed from the moment the model
    reports that you stopped, which is later than when you really did.
    """
    return inference.VAD(model="silero")


BUILDS = {
    "pipeline": pipeline,
    "speech-to-speech": speech_to_speech,
    "full-duplex": full_duplex,
}

# Things you can break on purpose, to hear what your listeners would hear.
TROUBLE = {"none", "brain", "jukebox"}


def setting(name: str, choices: dict | set, default: str) -> str:
    value = os.getenv(name, default)
    if value not in choices:
        raise ValueError(f"{name} must be one of: {', '.join(sorted(choices))}")
    return value


server = AgentServer()


@server.rtc_session(agent_name="dead-air")
async def go_live(ctx: JobContext) -> None:
    build = label = setting("DEAD_AIR_BUILD", BUILDS, "pipeline")
    trouble = setting("DEAD_AIR_TROUBLE", TROUBLE, "none")
    if build == "pipeline":
        manners = setting("DEAD_AIR_MANNERS", MANNERS, "polite")
        session = pipeline(manners, trouble)
        label = f"{build}, {manners}"
    else:
        # These models decide for themselves when to talk and when to stop.
        session = BUILDS[build]()

    studio = Studio()
    await studio.open()
    ctx.add_shutdown_callback(studio.close)

    show = Show(session, Meter(), studio, build)
    cohost = CoHost(Jukebox(jammed=trouble == "jukebox"))
    await session.start(agent=cohost, room=ctx.room)
    await ctx.connect()

    # Wait for the opening line to be ready, so nobody is charged for warming up.
    opening = session.generate_reply(
        instructions="Open the show in one or two sentences, then welcome the host."
    )
    await opening.wait_for_playout()

    result = await show.run()
    scorecard.save(label, result)

    if result["listeners"] > 0:
        ending = f"You made it to the end with {result['listeners']} listeners."
    else:
        ending = "The last listener just switched off."
    logger.info("Off air. %s Longest silence: %.1fs", ending, result["longest_silence"])
    await session.interrupt()
    await session.generate_reply(
        instructions=f"The show is over. {ending} Sign off in one sentence."
    )
    session.shutdown()


if __name__ == "__main__":
    cli.run_app(server)
