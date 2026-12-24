"""Runs the show: listens to the voice session, keeps score, updates the studio."""

import asyncio
import time
from dataclasses import asdict

from livekit.agents import (
    AgentSession,
    AgentStateChangedEvent,
    ConversationItemAddedEvent,
    UserStateChangedEvent,
)
from livekit.agents.inference import OverlappingSpeechEvent
from livekit.agents.llm import AvailabilityChangedEvent, ChatMessage, FallbackAdapter

from meter import Meter
from studio import Studio

# What the LiveKit measurements mean, in the order they happen.
LEGS = {
    "end_of_turn_delay": "Deciding you're done",
    "llm_node_ttft": "Thinking of a reply",
    "tts_node_ttfb": "Finding a voice",
}


class Show:
    def __init__(
        self,
        session: AgentSession,
        meter: Meter,
        studio: Studio,
        build: str = "pipeline",
    ) -> None:
        self.build = build
        self.meter = meter
        self.studio = studio
        self.legs: dict[str, float] = {}
        self.reply_times: list[float] = []
        self.stopped_for_you = 0
        self.kept_going = 0
        self.on_backup = False
        self._your_turn: dict[str, float] = {}

        session.on("user_state_changed", self._on_host)
        session.on("agent_state_changed", self._on_cohost)
        session.on("conversation_item_added", self._on_message)
        session.on("overlapping_speech", self._on_overlap)
        if isinstance(session.llm, FallbackAdapter):
            session.llm.on("llm_availability_changed", self._on_brain)

    def _on_host(self, event: UserStateChangedEvent) -> None:
        # speech_timestamp is when you really started or stopped, not when we noticed.
        at = event.speech_timestamp or event.created_at
        self.meter.talk("host", event.new_state == "speaking", at)

    def _on_cohost(self, event: AgentStateChangedEvent) -> None:
        if "speaking" in (event.new_state, event.old_state):
            self.meter.talk("cohost", event.new_state == "speaking", event.created_at)

    def _on_message(self, event: ConversationItemAddedEvent) -> None:
        if not isinstance(event.item, ChatMessage):
            return
        if event.item.role == "user":
            self._your_turn = dict(event.item.metrics)
            return
        if event.item.role != "assistant":
            return
        if event.item.interrupted:
            self.stopped_for_you += 1
            print("  You talked, and your co-host stopped", flush=True)
        if "e2e_latency" in event.item.metrics:
            measured = {**self._your_turn, **event.item.metrics}
            self.reply_times.append(measured["e2e_latency"])
            # A speech-to-speech model does everything at once, so it has no legs.
            relay = LEGS if self.build == "pipeline" else {}
            self.legs = {
                label: measured[key] for key, label in relay.items() if key in measured
            }
            legs = " | ".join(f"{k}: {v:.2f}s" for k, v in self.legs.items())
            print(f"  Reply took {self.reply_times[-1]:.2f}s  {legs}", flush=True)

    def _on_overlap(self, event: OverlappingSpeechEvent) -> None:
        # If the co-host finished first, nobody knows what your sound meant.
        if not event.is_interruption and not event.agent_ended:
            self.kept_going += 1
            print("  You made a sound, and your co-host kept going", flush=True)

    def _on_brain(self, event: AvailabilityChangedEvent) -> None:
        self.on_backup = not event.available
        status = "is back" if event.available else "failed, so the backup is on the air"
        print(f"  Brain {event.llm.model} {status}", flush=True)

    def state(self, now: float) -> dict:
        return {
            **asdict(self.meter.snapshot(now)),
            "show_seconds": self.meter.rules.show_seconds,
            "starting_listeners": self.meter.rules.starting_listeners,
            "grace_seconds": self.meter.rules.grace_seconds,
            "build": self.build,
            "reply_time": self.reply_times[-1] if self.reply_times else None,
            "reply_times": self.reply_times,
            "legs": self.legs,
            "stopped_for_you": self.stopped_for_you,
            "kept_going": self.kept_going,
            "on_backup": self.on_backup,
        }

    async def run(self) -> dict:
        """Go on air, and return the final state once the show is over."""
        self.meter.start(time.time())
        while True:
            state = self.state(time.time())
            await self.studio.show(state)
            if state["finished"]:
                return state
            await asyncio.sleep(0.1)
