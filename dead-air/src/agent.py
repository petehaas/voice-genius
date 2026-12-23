"""Dead Air, part 1: a radio co-host you can talk to."""

import logging
import textwrap

from dotenv import load_dotenv
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    TurnHandlingOptions,
    cli,
    inference,
)

from meter import Meter
from show import Show
from studio import Studio

load_dotenv(".env.local")
logger = logging.getLogger("dead-air")


class CoHost(Agent):
    def __init__(self) -> None:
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
                """
            )
        )


server = AgentServer()


@server.rtc_session(agent_name="dead-air")
async def go_live(ctx: JobContext) -> None:
    session = AgentSession(
        # The ears: speech to text.
        stt=inference.STT(model="assemblyai/assemblyai-stt-3-7-realtime-agent"),
        # The brain: decides what to say.
        llm=inference.LLM(model="google/gemma-4-31b-it"),
        # The voice: text to speech.
        tts=inference.TTS(
            model="fishaudio/s3-pro", voice="fa4c9eb3dccc4806b382b40d61c6b10a"
        ),
        turn_handling=TurnHandlingOptions(
            # The referee: decides when you have finished your thought.
            turn_detection=inference.TurnDetector(version="v1"),
            # Run the relay one leg at a time so each leg is easy to see.
            # Part 2 turns this head start back on.
            preemptive_generation={"enabled": False},
        ),
    )

    studio = Studio()
    await studio.open()
    ctx.add_shutdown_callback(studio.close)

    show = Show(session, Meter(), studio)
    await session.start(agent=CoHost(), room=ctx.room)
    await ctx.connect()

    # Wait for the opening line to be ready, so nobody is charged for warming up.
    opening = session.generate_reply(
        instructions="Open the show in one or two sentences, then welcome the host."
    )
    await opening.wait_for_playout()

    result = await show.run()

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
