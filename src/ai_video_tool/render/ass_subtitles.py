"""ASS (Advanced SubStation Alpha) subtitle generator with karaoke (\\k) tags.

We emit one ASS file per scene. Each event covers the whole scene, with
``\\kf<centiseconds>`` tags so the active word fills with a highlight colour.
"""
from __future__ import annotations

from pathlib import Path

from ai_video_tool.config import AppConfig
from ai_video_tool.models import Scene

_HEADER_TEMPLATE = """[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font},{size},{primary},{secondary},{outline},&H64000000,1,0,0,0,100,100,0,0,1,4,2,2,80,80,260,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _fmt_time(t: float) -> str:
    """Format seconds as ASS timestamp H:MM:SS.cc (centiseconds)."""
    if t < 0:
        t = 0.0
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h:d}:{m:02d}:{s:05.2f}"


def _escape_ass_text(s: str) -> str:
    return s.replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", "\\N")


def write_ass(scene: Scene, config: AppConfig, out_path: Path) -> Path:
    """Render an ASS file for a single scene.

    The full text is shown for the entire scene; the currently spoken word is
    highlighted via ``\\kf`` karaoke fill timings.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)

    header = _HEADER_TEMPLATE.format(
        w=config.video_width,
        h=config.video_height,
        font=config.subtitle_font,
        size=config.subtitle_font_size,
        primary=config.subtitle_primary_color,
        secondary=config.subtitle_highlight_color,
        outline=config.subtitle_outline_color,
    )

    duration = max(scene.duration, 0.5)
    timings = scene.word_timings

    if not timings:
        # Single static line for the entire scene
        line_text = _escape_ass_text(scene.text)
        body = (
            f"Dialogue: 0,{_fmt_time(0)},{_fmt_time(duration)},Default,,0,0,0,,{line_text}\n"
        )
    else:
        # Karaoke line: \kf<cs> per word, then the literal word
        parts: list[str] = []
        prev_end = 0.0
        for w in timings:
            # Pre-word gap (silence before this word) → \k on an empty piece
            gap_cs = max(0, int(round((w.start - prev_end) * 100)))
            if gap_cs > 0:
                parts.append(f"{{\\kf{gap_cs}}} ")
            cs = max(1, int(round((w.end - w.start) * 100)))
            parts.append(f"{{\\kf{cs}}}{_escape_ass_text(w.word)} ")
            prev_end = w.end
        line_text = "".join(parts).rstrip()
        # End time = scene duration so the highlight stays till end
        body = (
            "Dialogue: 0,"
            f"{_fmt_time(0)},{_fmt_time(duration)},Default,,0,0,0,,{line_text}\n"
        )

    out_path.write_text(header + body, encoding="utf-8")
    return out_path
