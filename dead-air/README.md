# Dead Air

You host a live radio show at two in the morning. Your co-host is an AI. Every
second of silence costs you listeners.

![The Dead Air studio, showing an audience meter and the timing of the last reply](docs/studio.png)

This is the demo for "Dead Air: Lessons for teaching machines to talk," a series by
[Pete Haas](https://petehaas.com). Each part adds to it. This version goes with part 4.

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

## Compare co-hosts

Marlowe comes in three builds. The pipeline uses separate models to hear, think, and
speak. The speech-to-speech build uses one model for everything. The full-duplex build
uses one model that keeps listening while it talks.

```console
DEAD_AIR_BUILD=pipeline lk agent console
DEAD_AIR_BUILD=speech-to-speech lk agent console
DEAD_AIR_BUILD=full-duplex lk agent console
```

Read [the host script](docs/host-script.md) in every show so the comparison is fair. Then
see how they did:

```console
uv run src/scorecard.py
```

## Teach Marlowe some manners

The pipeline has two sets of manners:

```console
DEAD_AIR_MANNERS=blunt lk agent console
DEAD_AIR_MANNERS=polite lk agent console
```

The blunt Marlowe answers after a short silence and stops for any sound you make. The
polite one, which is the default, listens for whether you've finished and whether you
meant to cut in. Try [the manners script](docs/manners-script.md) with each. The studio
counts how often Marlowe stopped for you, and how often it kept going through your
"uh-huh." The blunt Marlowe can't tell the difference, so that second count stays at zero.

The settings are in `MANNERS` in `src/agent.py`:

| If your agent | Try |
| --- | --- |
| Cuts people off | Raise `min_delay` under `endpointing` |
| Feels slow to answer | Lower `min_delay`, and keep `preemptive_generation` on |
| Stops for every "uh-huh" | Set `mode` to `adaptive` under `interruption` |
| Goes quiet after a cough | Set `resume_false_interruption` to `True` |

The speech-to-speech and full-duplex models make these decisions themselves, so
`DEAD_AIR_MANNERS` doesn't change them. LiveKit's plans include a monthly allowance for
the adaptive model when you run it on your own computer.

## Break things on purpose

Ask Marlowe for a song and it uses the station's jukebox, which is slow. Marlowe says so
instead of leaving dead air. Then try a show where something is broken:

```console
DEAD_AIR_TROUBLE=jukebox lk agent console
DEAD_AIR_TROUBLE=brain lk agent console
```

With the jukebox jammed, Marlowe should admit that the song isn't queued. With the brain
unplugged, a second model from another company takes over, and the studio says so. The
backup brain is part of the pipeline build only.

## Send in the difficult callers

Seven callers test how Marlowe behaves. One says "both," one changes their mind halfway,
and one needs real help. They type instead of talking, so they check what Marlowe says and
does, and not how it sounds.

```console
uv run pytest tests/callers.py
```

This uses real models, so it needs your keys and a little of your allowance. Models don't
answer the same way every time. If a caller fails, run it again and read the reply before
you change anything.

## How it works

| File | Job |
| --- | --- |
| `src/agent.py` | The co-host's personality, builds, and manners |
| `src/jukebox.py` | The slow, breakable service that Marlowe depends on |
| `src/show.py` | Listens for who is talking and measures each reply |
| `src/meter.py` | Turns silence into a score |
| `src/scorecard.py` | Saves each show and compares the builds |
| `src/studio.py`, `src/studio.html` | The page you watch |
| `src/rehearsal.py` | A scripted show with no AI |

### The relay in code

`src/agent.py` has one function for each build: `pipeline()` sets up the four runners
from part 1, while `speech_to_speech()` and `full_duplex()` replace them with one model.

- **Swap a runner** in the pipeline by changing its line. The others stay as they are.
- **`preemptive_generation`** lets the brain start on an answer before the referee's
  final call, much as people do. Part 1 turned it off so you could watch one leg at a
  time. It's on again here, so every build runs its best race.
- **Voice activity detection** (VAD) runs alongside the relay. It's a small model that
  keeps answering one question: is anybody talking?

### Reading the reply times

After each reply, the studio shows three bars:

- **Deciding you're done** is the referee. With the turn detector used here, it waits at
  least 0.3 seconds, because cutting people off is worse than a short pause.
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

These need no account or network:

```console
uv run pytest
```
