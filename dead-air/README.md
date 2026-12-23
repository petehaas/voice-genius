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

A show lasts three minutes. Running it uses your LiveKit account's allowance.

## How it works

| File | Job |
| --- | --- |
| `src/agent.py` | The co-host: its ears, brain, voice, and personality |
| `src/show.py` | Listens for who is talking and measures each reply |
| `src/meter.py` | Turns silence into a score |
| `src/studio.py`, `src/studio.html` | The page you watch |
| `src/rehearsal.py` | A scripted show with no AI |

To change the game, edit `Rules` in `src/meter.py`. To change your co-host, edit the
instructions in `src/agent.py`.

## Tests

```console
uv run pytest
```
