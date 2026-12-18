---
name: make-explainer-video
description: >-
  Turn an explanation of how a system works (a data path, a failure mode, a set of fix options, a protocol)
  into a short animated explainer video with Manim and a local Kokoro voiceover, rendered to MP4. Use when the user runs
  /make-explainer-video, or asks for an explainer video, animation, or "3Blue1Brown style" walkthrough
  of a system, query, pipeline, or design.
disable-model-invocation: true
---

# Make Explainer Video

Produces a narrated MP4, about 2-4 minutes long, that teaches one idea per chapter, using Manim Community Edition with plain `Text` (no LaTeX on this machine). The goal is clarity, in the spirit of 3Blue1Brown: one recurring visual, motion that shows cause and effect, short captions, and a voiceover that sounds like a good YouTube explainer. Copying his look is optional.

Narration is on by default. Skip it only if the user asks for a silent video.

```
Task Progress:
- [ ] 1. Pin down the question, audience and facts
- [ ] 2. Storyboard and narration script
- [ ] 3. Set up the environment and project folder
- [ ] 4. Write the scene
- [ ] 5. Draft render and frame check
- [ ] 6. Final render and hand-off
```

## 1. Pin down the question, audience and facts

- State the single question the video answers, for example "why do heavy queries fail, and what does each fix do?"
- If the system, audience, or scope is ambiguous, ask before storyboarding (use AskQuestion).
- Ground every claim in something read this session: code, docs, metrics, query results, or earlier analysis in the chat. Do not invent mechanisms.
- Round numbers for teaching ("about 2M rows"). In the hand-off, say they are rounded and point to the exact source.

## 2. Storyboard and narration script

Write the storyboard in chat as a short list before coding (no approval wait unless scope was unclear).

- **Hook (15-25 s):** the problem as a user or operator sees it, with the limit that matters (a budget, a timeout, a queue depth).
- **One recurring visual metaphor** reused in every chapter, so the viewer compares like with like. Good defaults:
  - a budget meter with a dashed limit line that turns red when crossed (`meter()` in the kit)
  - boxes for storage units (partitions, shards, months) with dots for records
  - a clock that counts toward a timeout (`live_text`)
  - a grid of cells for columns times rows
- **One chapter per idea (15-25 s each).** Each one follows the same four beats:
  1. Before: the visual in its failing state.
  2. Mechanism: animate what changes, for example dots sorting or a query splitting.
  3. Effect: the meter or clock moves to the new value.
  4. Limit: what it does not fix, or what it costs.
- **Closing summary table:** each approach next to what it helps.
- Keep captions under about 80 characters, in plain language (no internal identifiers), with no em-dashes.
- Colors carry meaning everywhere: green = within limits, red = failing, yellow = focus, blue = headings.

### Narration script

Write one spoken line per visual beat. The caption stays short on screen; the spoken line says more.

- **Sound like a good YouTube explainer, not a dry voiceover.** Talk to the viewer: "So, a creator sells a game pass. How does that sale actually end up on their page? Let's follow it."
- Use the moves that make explainers feel alive, in moderation:
  - pose the viewer's question, then answer it ("So who moves those rows? That's the connector.")
  - flag the confusing part ("Here's the part that trips people up.")
  - name a surprise ("Here's something that surprises people.")
  - set up a trade-off ("The catch? ...")
  - plant a term for later ("Hang on to that one, it comes back later.")
- Use contractions, short sentences, and commas where a speaker would breathe. Avoid internal identifiers in speech; say what a thing does.
- Spell words the way they should sound when the voice gets them wrong, in the spoken text only (for example `Engine X` for `Nginx`). Check with Kokoro's phonemizer before rendering (see [reference.md](reference.md)).
- **Budget the length.** Speech runs about 150 words a minute after pauses. A 3-minute video is about 450 words, or roughly 25 lines. 44 lines came out at about 5.5 minutes. Cut side notes before speeding the voice up.

## 3. Set up the environment and project folder

```bash
~/.cursor/skills/make-explainer-video/scripts/setup_env.sh          # one time; reuses the shared env afterward
~/.cursor/skills/make-explainer-video/scripts/new_video.sh <slug>   # prints the new folder
```

`new_video.sh` creates `~/agent-artifacts/<date>-<slug>-video/` with `kit.py` and a starter `scene.py`.

`setup_env.sh` also installs the narration voice: [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) through `kokoro-mlx`, spaCy's small English model, and the Kokoro weights (from Hugging Face, into the local cache). Kokoro is Apache-2.0 for both code and weights, runs offline on Apple Silicon at about 10x real time, and needs macOS 14 or later.

### Voice

- Use Kokoro voice **`af_heart`** (female, the default in `kit.py`). Use **`am_michael`** when the user wants a male voice.
- Those are the only two that sounded natural in a side-by-side test. `af_bella` and the macOS voices, including Ava (Premium), sounded worse. Do not substitute another voice without asking.
- Change the voice or speed with `VOICE` and `VOICE_SPEED` at the top of the video folder's `kit.py`.
- The LLM gateway has no text-to-speech models (checked November 2026), and cloud voices would send the script to an outside service. Stay on Kokoro.

## 4. Write the scene

Edit `scene.py` in the project folder. Subclass `ExplainerScene` from `kit.py`, and give each chapter its own method that ends with `self.clear_all()`.

Kit helpers (read [scripts/kit.py](scripts/kit.py) for their signatures):

- `title_card(title, subtitle)`
- `chapter(n, title)`
- `caption(text, color=...)`: one caption slot that replaces itself
- `drop_caption()`
- `clear_all()`: clears updaters, then fades everything
- `meter(max_value, limit, ...)`: returns `(group, value_tracker, limit_tracker)`
- `align_left_edges(groups, reference)`
- `shade(mobjects)`: dims by covering
- `live_text(fn, ...)`
- `summary_table(title, rows)`
- `fmt_count`
- `voice(text)`: a context manager. It renders the line with Kokoro (cached in `voice/`, loudness-normalized), starts it, runs the animations inside the block under it, then waits until the line ends. The voice always finishes before the next beat, so editing a line never breaks sync.
- `say(text, caption)`: a narration line with only a caption change.

Narration pattern:

```python
with self.voice("So who moves those rows into ClickHouse? That's the connector."):
    self.chapter(3, "Connector: from topic into a table")
    self.play(FadeIn(batch))
    self.caption("A sink connector is a small job run by the connector team", wait=0)
self.say("That's on purpose. ClickHouse loves a few big inserts.", "ClickHouse prefers few big inserts")
```

- Inside a `voice` block, pass `wait=0` to `caption`, `hold=0` to `title_card` and `summary_table`. The narration sets the pacing.
- Keep each block's animations shorter than its line. If they run longer, the voice ends early and the scene just continues, which is fine but leaves silence.
- Put the chapter heading inside the first `voice` block of the chapter, so the chapter does not open with silence.


Before writing, read the pitfalls in [reference.md](reference.md). The two that crash renders most often are animating a group that contains `always_redraw` children, and anything that needs LaTeX.

## 5. Draft render and frame check

```bash
~/.cursor/skills/make-explainer-video/scripts/render.sh <video-dir> draft [SceneClass] [name]
```

- The draft renders at 480p15 in about 25 s, plus about 30 s the first time narration clips are generated. The script prints the MP4 path, its duration, and one still frame every 15 s.
- The agent cannot hear audio. Confirm the MP4 has an audio stream about as long as the video (`ffprobe -show_entries stream=codec_type,duration`) and that it is not silent (`ffmpeg -af volumedetect`, mean volume around -20 dB).
- On failure it prints the last animation and the error. Map the animation back to the scene method, fix it, and re-run.
- Read several frames with the Read tool and check for:
  - overlapping labels
  - text cut off at the frame edge
  - captions colliding with on-screen text
  - misaligned repeated widgets
  - a highlight that boxes the wrong thing
- Fix and re-render until the frames are clean. A frame caught mid-transition, with two captions crossfading, is fine.

## 6. Final render and hand-off

```bash
~/.cursor/skills/make-explainer-video/scripts/render.sh <video-dir> final [SceneClass] [name]
```

The final render is 1080p30 and takes about 1 minute for a 3-minute video. Spot-check 2 frames from it.

Then reply with:

- A clickable link to the MP4, its length, and resolution.
- One line per chapter on what it shows. Embed 1-2 stills with `![alt](/abs/path.png)`.
- A note on which numbers are rounded or illustrative, and where the exact figures live.
- The voice used, a few sample spoken lines, and a request to listen before sharing, since the agent cannot hear the result. Name any respellings made for pronunciation.
- A link to `scene.py` and the re-render command, so the user can change wording or timing.
- Anything installed for the first time (Homebrew packages, the shared environment).

The output stays under `~/agent-artifacts/`, never in a repo.
