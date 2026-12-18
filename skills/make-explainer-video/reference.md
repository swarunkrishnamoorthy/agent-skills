# Pitfalls and fixes

## Environment

- **`pip install manim` fails building `pycairo`:** Homebrew `cairo`, `pango` and `pkg-config` are missing. `setup_env.sh` installs them.
- **System Python is too new for Manim's wheels:** use a `uv` venv on Python 3.12, as `setup_env.sh` does.
- **No LaTeX installed:** `Tex`, `MathTex`, `DecimalNumber`, `Integer`, `Variable`, and axes or number-line number labels all need it and fail at render time.
  - Use `Text` for everything.
  - For a changing number, use `live_text(lambda: f"{tracker.get_value():.1f} s", font_size=36)`.
- **The default font is serif and hard to read at small sizes:** `kit.py` sets Avenir Next. `Helvetica Neue` and `Helvetica` are also installed. Check others with `manimpango.list_fonts()`.

## Render crashes

- **`ValueError: zip() argument 2 is shorter than argument 1`:** an animation targeted a group whose `always_redraw` children change their number of submobjects between frames (any redrawn `Text` whose length changes). Examples: `group.animate.set_opacity(...)`, `Indicate(group)`, and `FadeIn(group, shift=...)` while a tracker is moving.
  - To dim, cover the group with `self.shade(...)` instead.
  - To highlight, draw a `SurroundingRectangle` around the static frame (`group[0]`).
  - `FadeIn` of a meter while its tracker is still is fine.
- **Flicker or a crash on fade-out:** `clear_all()` clears updaters before fading. Use it rather than fading redrawn objects yourself.
- **Finding which line crashed:** Manim logs `Animation N: <AnimationType>(<first mobject>)`. `render.sh` prints the last two. Match the mobject text to the scene method.

## Layout

- **Repeated widgets drift sideways:** `move_to` centers the whole group, labels and numbers included, so meters with different label widths start at different x positions. Call `align_left_edges(groups, reference)` after positioning.
- **Repeated limit labels stack on top of each other:** show the limit label on one meter only (`show_limit_label=False` on the rest).
- **Captions collide with on-screen text:** keep explanatory text in the caption slot. Put any extra line, such as a sum or a formula, at about y = -2.4 or higher, and call `drop_caption()` before the next on-screen element.
- **`SurroundingRectangle` around items in two separate containers draws one huge box:** box each container's items separately and group the boxes.
- **Frame budget:** the frame is about 14.2 x 8 units. 11 boxes 1.05 wide with 0.08 gaps is about the widest row that fits. `caption` and `chapter` scale text down past 13 units wide.

## Checking frames

- **The Read tool caches images by path.** A re-extracted frame with the same file name shows the old image. `render.sh` stamps each frame name with the render time. When extracting frames by hand, use a new name each time.
- Sample mid-chapter. A frame during a crossfade shows two captions overlapping, and that is expected.

## Narration

- **`error: No virtual environment found; run uv venv` and the render exits with no traceback:** Kokoro's phonemizer tried to download spaCy's `en_core_web_sm` with a bare `uv pip install`. `setup_env.sh` installs it explicitly; re-run it, or install the wheel with `uv pip install --python <env>/bin/python`.
- **`ValueError: ... wait() has a duration of 0`:** a `caption(..., wait=0)` inside a `voice` block, on an old `kit.py`. The current kit skips zero waits; copy it into the video folder again.
- **Kokoro mispronounces a word:** check what it will say before rendering, and respell only the spoken text.

  ```bash
  ~/agent-artifacts/.explainer-video-env/bin/python -c "
  from kokoro_mlx import Phonemizer
  p = Phonemizer('a')
  for w in ['Nginx', 'Engine X', 'ClickHouse', 'C3']: print(w, p.phonemize(w)[0])"
  ```

  Respell any brand name the voice mangles. `ClickHouse`, `Kafka`, `SQL` ("sequel"), `C3` and `materialized` come out fine.
- **Changing `VOICE` or `VOICE_SPEED` regenerates every clip:** the cache key includes both. Editing one line regenerates only that clip.
- **Kokoro output is about 8 dB quieter than macOS voices:** `narration_clip` loudness-normalizes every clip to -16 LUFS. Do not mix clips from another voice engine in without the same step.
- **macOS 13 or an Intel Mac:** `kokoro-mlx` needs Apple Silicon and macOS 14+. Fall back to `say -v "Ava (Premium)"` (a free download in System Settings > Accessibility > Read & Speak > System voice > Manage Voices) and tell the user the voice is worse.

## Timing defaults

- `caption(..., wait=1.6)` is enough for about 70 characters. Raise it for denser captions.
- Mechanism animations: 2-2.5 s. Meter moves: 1.5-2.5 s. Chapter heading: 0.8 s.
- About 6-7 captions per chapter puts a chapter at 20-25 s.
