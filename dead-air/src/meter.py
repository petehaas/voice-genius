"""The on-air meter: turns silence into a score.

This file knows nothing about AI or audio. It is told when each person starts and
stops talking, and works out how many listeners are left.
"""

from dataclasses import dataclass, field
from typing import Literal

Speaker = Literal["host", "cohost"]


@dataclass
class Rules:
    show_seconds: float = 180
    starting_listeners: float = 1000
    # A short pause sounds natural, so the first second of any silence is free.
    grace_seconds: float = 1.0
    lost_per_second: float = 60
    gained_per_second: float = 4


@dataclass
class Snapshot:
    elapsed: float
    listeners: int
    talking: list[Speaker]
    silence: float
    # Who the show is waiting for: whoever did not speak last.
    waiting_for: Speaker | None
    longest_silence: float
    dead_air: dict[Speaker, float]
    finished: bool


@dataclass
class Meter:
    rules: Rules = field(default_factory=Rules)
    _started_at: float | None = None
    _changes: list[tuple[float, Speaker, bool]] = field(default_factory=list)

    def start(self, at: float) -> None:
        self._started_at = at

    def talk(self, speaker: Speaker, talking: bool, at: float) -> None:
        """Record that someone started or stopped talking.

        `at` can be in the past. A voice agent only learns that you stopped talking
        after it has heard some silence, so the news always arrives late.
        """
        self._changes.append((at, speaker, talking))

    def snapshot(self, now: float) -> Snapshot:
        """Replay the show up to `now`. Replaying is what makes late news safe."""
        rules = self.rules
        if self._started_at is None:
            return Snapshot(
                0, round(rules.starting_listeners), [], 0, None, 0, _nobody(), False
            )

        start = self._started_at
        end = min(now, start + rules.show_seconds)
        listeners = rules.starting_listeners
        talking: set[Speaker] = set()
        waiting_for: Speaker | None = "cohost"
        quiet_since = clock = start
        longest = 0.0
        dead_air = _nobody()

        changes = sorted(self._changes, key=lambda change: change[0])
        for at, speaker, is_talking in [*changes, (end, None, False)]:
            at = min(max(at, start), end)

            if talking:
                listeners += (at - clock) * rules.gained_per_second
            else:
                costly_from = max(clock, quiet_since + rules.grace_seconds)
                costly = max(0.0, at - costly_from)
                runs_out_after = listeners / rules.lost_per_second
                if costly and costly >= runs_out_after:
                    dead_air[waiting_for] += runs_out_after
                    end = costly_from + runs_out_after
                    listeners, clock = 0.0, end
                    longest = max(longest, end - quiet_since)
                    break
                listeners -= costly * rules.lost_per_second
                dead_air[waiting_for] += costly
                longest = max(longest, at - quiet_since)
            clock = at

            if speaker is None:
                break
            if is_talking:
                talking.add(speaker)
            elif speaker in talking:
                talking.remove(speaker)
                if not talking:
                    quiet_since = at
                    waiting_for = "host" if speaker == "cohost" else "cohost"

        off_air = listeners <= 0 or end >= start + rules.show_seconds
        return Snapshot(
            elapsed=clock - start,
            listeners=round(listeners),
            talking=sorted(talking),
            silence=0 if talking else clock - quiet_since,
            waiting_for=None if talking else waiting_for,
            longest_silence=longest,
            dead_air=dead_air,
            finished=off_air,
        )


def _nobody() -> dict[Speaker, float]:
    return {"host": 0.0, "cohost": 0.0}
