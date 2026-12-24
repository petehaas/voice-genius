# Dead Air

You host a live radio show at two in the morning. Your co-host is an AI. Every
second of silence costs you listeners.

![The Dead Air studio, showing an audience meter and the timing of the last reply](docs/studio.png)

This is the demo for part 1 of "Dead Air: Lessons for teaching machines to talk," a
series by [Pete Haas](https://petehaas.com). Each part adds to it.

## Watch a rehearsal

From this `dead-air` folder, run the commands below. You need
[uv](https://docs.astral.sh/uv/getting-started/installation/), but no account or
microphone.

```console
uv run src/rehearsal.py
```

Open http://localhost:8420. The rehearsal is silent, and its timings are made up to
show how the meter works.

## Host the show

1. Create a project at [LiveKit Cloud](https://cloud.livekit.io).
2. Copy `.env.example` to `.env.local` and fill in the project's URL, API key, and
   API secret. These cover the speech and language models too.
3. Install the LiveKit CLI. On a Mac, that's `brew install livekit-cli`. For other
   systems, see [LiveKit's instructions](https://docs.livekit.io/reference/developer-tools/livekit-cli/).
4. Put on headphones, so the co-host doesn't hear itself, and go live:

   ```console
   uv sync
   lk agent console
   ```

5. Open http://localhost:8420 and keep talking.

If a rehearsal is still running, the live show takes over its page. If you see a message
that port 8420 is in use, another program has it. Close that program and try again.

A show lasts three minutes. Running it uses your LiveKit account's allowance.

## How it works

| File | Job |
| --- | --- |
| `src/agent.py` | The co-host: its ears, brain, voice, and personality |
| `src/show.py` | Listens for who is talking and measures each reply |
| `src/meter.py` | Turns silence into a score |
| `src/studio.py`, `src/studio.html` | The page you watch |
| `src/rehearsal.py` | A scripted show with no AI |

### The relay in code

`src/agent.py` sets up the four runners from the article:

```python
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
```

- **Swap a runner** by changing its line. The others stay as they are.
- **`preemptive_generation`** lets the brain start on an answer before the referee's
  final call, much as people do. LiveKit has it on by default. It's off here so you can
  watch one leg at a time.
- **Voice activity detection** (VAD) runs alongside the relay. It's a small model that
  keeps answering one question: is anybody talking?

### Reading the reply times

After each reply, the studio shows three bars:

- **Deciding you're done** is the referee. By default, LiveKit waits
  [at least half a second](https://docs.livekit.io/agents/logic/turns/tuning.md) here,
  because cutting people off is worse than a short pause.
- **Thinking of a reply** is the time until the model's first word.
- **Finding a voice** is the time until the first sound.

The last two stop at the *first* word and the *first* sound because the reply is
streamed: the voice starts reading while the brain is still writing.

An agent only learns that you stopped talking after it has heard some silence, so that
news always arrives late. LiveKit also reports when your speech really ended, and the
meter goes back and corrects the score from there.

### Make it yours

To change the game, edit `Rules` in `src/meter.py`. To change your co-host, edit the
instructions in `src/agent.py`.

## Tests

```console
uv run pytest
```
