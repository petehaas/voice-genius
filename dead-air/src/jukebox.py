"""The station's old jukebox: slow, limited, and sometimes broken.

It stands in for whatever your agent depends on, such as an order system or a calendar.
"""

import asyncio


class JukeboxJammed(Exception):
    pass


class Jukebox:
    def __init__(self, seconds: float = 3.0, jammed: bool = False) -> None:
        self.seconds = seconds
        self.jammed = jammed
        self.queue: list[str] = []

    async def add(self, songs: list[str]) -> list[str]:
        """Queue every song, or none of them."""
        await asyncio.sleep(self.seconds)
        if self.jammed:
            raise JukeboxJammed
        self.queue.extend(songs)
        return self.queue
