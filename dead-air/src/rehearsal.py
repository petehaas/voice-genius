"""Watch a scripted show in the studio. No microphone, account, or AI needed.

The timings below are made up. They show how the meter works, not how fast any
real voice agent is.
"""

import asyncio
import time
from types import SimpleNamespace

from meter import Meter
from show import LEGS, Show
from studio import Studio

# (who talks, for how long, then how long the silence lasts)
SCRIPT = [
    ("cohost", 5.0, 0.6),
    ("host", 4.0, 0.9),
    ("cohost", 4.5, 0.4),
    ("host", 3.0, 2.6),
    ("cohost", 4.0, 3.4),
    ("host", 3.5, 1.1),
    ("cohost", 5.0, 0.5),
    ("host", 2.5, 4.2),
    ("cohost", 4.0, 0.7),
]


async def rehearse(studio: Studio) -> None:
    print("  Rehearsal starts in 5 seconds. Open the page now.", flush=True)
    await asyncio.sleep(5)

    show = Show(SimpleNamespace(on=lambda *_: None, llm=None), Meter(), studio)
    on_air = asyncio.create_task(show.run())
    await asyncio.sleep(0)
    while not on_air.done():
        for who, seconds, silence in SCRIPT:
            show.meter.talk(who, True, time.time())
            await asyncio.sleep(seconds)
            show.meter.talk(who, False, time.time())
            if who == "host":
                show.reply_times.append(silence)
                shares = (0.45, 0.33, 0.22)
                show.legs = {
                    label: silence * share
                    for label, share in zip(LEGS.values(), shares, strict=True)
                }
            await asyncio.sleep(silence)
            if on_air.done():
                break
    await asyncio.sleep(60)


async def main() -> None:
    studio = Studio()
    await studio.open()
    rehearsal = asyncio.create_task(rehearse(studio))
    closed = asyncio.create_task(studio.closed.wait())
    await asyncio.wait({rehearsal, closed}, return_when=asyncio.FIRST_COMPLETED)
    if closed.done():
        print("  Another show has taken over the studio. Rehearsal over.", flush=True)
        rehearsal.cancel()
    else:
        await rehearsal
        await studio.close()


if __name__ == "__main__":
    asyncio.run(main())
