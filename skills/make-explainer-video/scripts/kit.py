"""Reusable helpers for explainer videos built with Manim Community Edition.

Everything here uses Text (Pango), never Tex/MathTex/DecimalNumber, because no LaTeX is installed.
"""

import contextlib
import hashlib
import os
import subprocess

from manim import *

Text.set_default(font="Avenir Next")

# Kokoro-82M voices; af_heart and am_michael are the only ones that sounded natural in a side-by-side test.
VOICE = "af_heart"
VOICE_SPEED = 1.0
_kokoro = None

OK = GREEN
BAD = RED
FOCUS = YELLOW
HEADING = BLUE_B
MUTED = GREY_C


def fmt_count(v):
    if v >= 1e9:
        return f"{v / 1e9:.1f}B"
    if v >= 1e6:
        return f"{v / 1e6:.1f}M"
    if v >= 1e3:
        return f"{v / 1e3:.0f}K"
    return f"{v:.0f}"


def meter(max_value, limit, width=6.5, label="Rows read", show_limit_label=True, fmt=fmt_count, limit_name="cap"):
    """Horizontal budget bar that turns red when the value passes the limit.

    Returns (group, value_tracker, limit_tracker). Animate with tracker.animate.set_value(x).
    The group contains always_redraw parts: add it with self.add or FadeIn once, and never
    animate the group itself (set_opacity, scale, Indicate) because its children change each frame.
    """
    value = ValueTracker(0)
    cap = ValueTracker(limit)
    frame = Rectangle(width=width, height=0.35, stroke_color=GREY_B)

    def fill():
        v = min(value.get_value(), max_value)
        color = BAD if value.get_value() > cap.get_value() else OK
        return Rectangle(
            width=max(width * v / max_value, 0.001), height=0.35, fill_color=color, fill_opacity=0.85, stroke_width=0
        ).move_to(frame.get_left(), aligned_edge=LEFT)

    def limit_line():
        x = frame.get_left()[0] + width * cap.get_value() / max_value
        line = DashedLine([x, frame.get_bottom()[1] - 0.15, 0], [x, frame.get_top()[1] + 0.15, 0], color=FOCUS)
        if not show_limit_label:
            return VGroup(line)
        text = Text(f"{limit_name} {fmt(cap.get_value())}", font_size=18, color=FOCUS).next_to(line, UP, buff=0.05)
        return VGroup(line, text)

    number = always_redraw(lambda: Text(fmt(value.get_value()), font_size=24).next_to(frame, RIGHT, buff=0.25))
    title = Text(label, font_size=20, color=GREY_A).next_to(frame, LEFT, buff=0.25)
    return VGroup(frame, always_redraw(fill), always_redraw(limit_line), number, title), value, cap


def align_left_edges(groups, reference):
    """Line repeated meters up by their bar frame (index 0), not by group center."""
    for g in groups:
        g.shift(RIGHT * (reference[0].get_left()[0] - g[0].get_left()[0]))


def narration_clip(text):
    """Renders one narration line to voice/<hash>.wav (cached by voice, speed and text); returns (path, seconds)."""
    global _kokoro
    os.makedirs("voice", exist_ok=True)
    key = hashlib.sha1(f"{VOICE}|{VOICE_SPEED}|{text}".encode()).hexdigest()[:12]
    path = f"voice/{key}.wav"
    if not os.path.exists(path):
        if _kokoro is None:
            from kokoro_mlx import KokoroTTS

            _kokoro = KokoroTTS.from_pretrained()
        raw = f"voice/{key}.raw.wav"
        _kokoro.save(text, raw, voice=VOICE, speed=VOICE_SPEED, sample_rate=48000)
        # Kokoro comes out about 8 dB quieter than typical narration; normalize so every clip matches.
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", raw, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", path],
            check=True,
        )
        os.remove(raw)
    duration = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]
    )
    return path, float(duration)


def live_text(fn, **text_kwargs):
    """A Text that re-renders every frame from fn(); use for clocks and counters."""
    return always_redraw(lambda: Text(fn(), **text_kwargs))


class ExplainerScene(Scene):
    """Base scene with one caption slot, chapter headings, and safe clearing."""

    def setup(self):
        self.caption_mob = None

    def wait(self, duration=DEFAULT_WAIT_TIME, *args, **kwargs):
        # Narrated scenes pass wait=0 to caption(); Manim rejects zero-length waits.
        if duration > 0:
            super().wait(duration, *args, **kwargs)

    @contextlib.contextmanager
    def voice(self, text, tail=0.3):
        """Plays a narration line; animations inside the block run under it, then the scene waits for it to end."""
        path, duration = narration_clip(text)
        start = self.renderer.time
        self.add_sound(path)
        yield
        remaining = duration + tail - (self.renderer.time - start)
        if remaining > 0:
            self.wait(remaining)

    def say(self, text, caption=None, color=WHITE):
        """Narration line with an optional short on-screen caption and no other animation."""
        with self.voice(text):
            if caption:
                self.caption(caption, wait=0, color=color)

    def title_card(self, title, subtitle=None, hold=1.2):
        t = Text(title, font_size=44)
        parts = [Write(t)]
        group = [t]
        if subtitle:
            s = Text(subtitle, font_size=30, color=GREY_A).next_to(t, DOWN)
            parts.append(FadeIn(s, shift=UP * 0.2))
            group.append(s)
        self.play(*parts)
        self.wait(hold)
        self.play(*[FadeOut(m) for m in group])

    def chapter(self, number, title):
        head = Text(f"{number}. {title}", font_size=34, color=HEADING).to_edge(UP, buff=0.35)
        if head.width > 13:
            head.scale_to_fit_width(13)
        self.play(Write(head), run_time=0.8)
        return head

    def caption(self, text, wait=1.6, color=WHITE):
        new = Text(text, font_size=24, color=color).to_edge(DOWN, buff=0.35)
        if new.width > 13:
            new.scale_to_fit_width(13)
        if self.caption_mob is None:
            self.play(FadeIn(new, shift=UP * 0.2), run_time=0.5)
        else:
            self.play(FadeOut(self.caption_mob, shift=UP * 0.2), FadeIn(new, shift=UP * 0.2), run_time=0.5)
        self.caption_mob = new
        self.wait(wait)

    def drop_caption(self):
        if self.caption_mob is not None:
            self.play(FadeOut(self.caption_mob), run_time=0.4)
            self.caption_mob = None

    def shade(self, mobjects, opacity=0.75):
        """Dim mobjects by covering them; safe for groups with always_redraw children."""
        cover = SurroundingRectangle(mobjects, buff=0.25, stroke_width=0, fill_color=BLACK, fill_opacity=opacity)
        self.play(FadeIn(cover))
        return cover

    def clear_all(self):
        for m in self.mobjects:
            m.clear_updaters()
        if self.mobjects:
            self.play(*[FadeOut(m) for m in self.mobjects], run_time=0.6)
        self.caption_mob = None

    def summary_table(self, title, rows, left_width=5.3, hold=3):
        head = Text(title, font_size=36, color=HEADING).to_edge(UP, buff=0.4)
        table = VGroup(
            *[VGroup(Text(a, font_size=26, color=FOCUS), Text(b, font_size=26)) for a, b in rows]
        ).arrange(DOWN, aligned_edge=LEFT, buff=0.32)
        for r in table:
            r[1].next_to(r[0], RIGHT).align_to(table, LEFT).shift(RIGHT * left_width)
        table.move_to(DOWN * 0.3)
        if table.width > 13:
            table.scale_to_fit_width(13)
        self.play(Write(head))
        self.play(LaggedStart(*[FadeIn(r, shift=RIGHT * 0.3) for r in table], lag_ratio=0.35), run_time=3)
        self.wait(hold)
