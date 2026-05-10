# Copyright (C) 2025 WhiteLotus Media (modifications)
# Copyright (C) 2025 AIDC-AI (original Pixelle-Video upstream)
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.

"""
Subtitle service: generate SRT timeline from a Storyboard and optionally
burn captions onto a video via FFmpeg ``subtitles`` filter.

Phase B (subtitle styling): user-controlled font / size / colors / stroke /
shadow are translated to ASS ``force_style`` overrides which FFmpeg accepts.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

from loguru import logger


# ---------------------------------------------------------------------------
# Subtitle style descriptor
# ---------------------------------------------------------------------------
@dataclass
class SubtitleStyle:
    """Resolved style values fed into FFmpeg ``force_style``.

    Colors are accepted as ``#RRGGBB`` (HTML hex) and normalised internally
    to libass ``&HBBGGRR`` ordering.
    """

    enabled: bool = False
    font_name: str = "Arial"
    font_size: int = 48
    primary_color: str = "#FFFFFF"   # Fill color
    outline_color: str = "#000000"   # Stroke color
    back_color: str = "#000000"      # Shadow color
    outline: float = 2.0             # Stroke thickness (px)
    shadow: float = 1.0              # Shadow distance (px)
    bold: bool = True
    alignment: int = 2               # ASS numpad alignment: 2=bottom-center
    margin_v: int = 70               # Vertical margin in pixels

    # Where the SRT lives on disk (fully resolved before burning).
    srt_path: Optional[str] = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _hex_to_ass(color: str) -> str:
    """Convert ``#RRGGBB`` → libass ``&HBBGGRR``."""
    color = color.strip().lstrip("#")
    if len(color) != 6:
        return "&HFFFFFF"
    r, g, b = color[0:2], color[2:4], color[4:6]
    return f"&H{b.upper()}{g.upper()}{r.upper()}"


def _seconds_to_srt_ts(value: float) -> str:
    """Format ``seconds`` as ``HH:MM:SS,mmm`` for SRT."""
    if value < 0:
        value = 0.0
    hours = int(value // 3600)
    minutes = int((value % 3600) // 60)
    seconds = int(value % 60)
    millis = int(round((value - int(value)) * 1000))
    if millis >= 1000:
        millis = 999
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


def _wrap_subtitle_text(text: str, max_chars_per_line: int = 42) -> str:
    """Insert soft line breaks roughly every ``max_chars_per_line`` chars.

    Uses simple greedy word-wrapping; safe for Vietnamese / CJK because
    we keep entire words intact and only break on spaces.
    """
    text = (text or "").strip()
    if not text:
        return ""

    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = (current + " " + word).strip() if current else word
        if len(candidate) > max_chars_per_line and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    # Hard-cap at 3 lines so the caption stays unobtrusive.
    return "\n".join(lines[:3])


def build_srt_from_storyboard(
    frames: Iterable,
    output_srt_path: str,
    *,
    max_chars_per_line: int = 42,
) -> str:
    """Build a single SRT file covering the entire storyboard timeline.

    Each frame contributes one cue. Frames with an empty narration or
    zero duration are skipped (they cannot show anything anyway).

    Args:
        frames: Iterable of objects with ``narration`` and ``duration``.
        output_srt_path: Where the SRT file is written.
        max_chars_per_line: Soft wrap width.

    Returns:
        The path passed in ``output_srt_path``.
    """
    cursor = 0.0
    cues: list[str] = []
    cue_index = 1
    for frame in frames:
        narration = (getattr(frame, "narration", None) or "").strip()
        duration = float(getattr(frame, "duration", 0.0) or 0.0)
        if duration <= 0:
            continue
        start = cursor
        end = cursor + duration
        cursor = end
        if not narration:
            # Still consume the timeline budget even if we don't render text.
            continue

        wrapped = _wrap_subtitle_text(narration, max_chars_per_line)
        cues.append(
            f"{cue_index}\n"
            f"{_seconds_to_srt_ts(start)} --> {_seconds_to_srt_ts(end)}\n"
            f"{wrapped}\n"
        )
        cue_index += 1

    output_path = Path(output_srt_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(cues), encoding="utf-8")
    logger.info(f"📝 Built SRT with {cue_index - 1} cues -> {output_path}")
    return str(output_path)


def _build_force_style(style: SubtitleStyle) -> str:
    """Return the ``force_style=`` argument body for FFmpeg subtitles filter."""
    primary = _hex_to_ass(style.primary_color)
    outline = _hex_to_ass(style.outline_color)
    back = _hex_to_ass(style.back_color)
    bold_flag = -1 if style.bold else 0
    return ",".join(
        [
            f"FontName={style.font_name}",
            f"FontSize={int(style.font_size)}",
            f"PrimaryColour={primary}",
            f"OutlineColour={outline}",
            f"BackColour={back}",
            "BorderStyle=1",
            f"Outline={style.outline:.1f}",
            f"Shadow={style.shadow:.1f}",
            f"Bold={bold_flag}",
            f"Alignment={int(style.alignment)}",
            f"MarginV={int(style.margin_v)}",
        ]
    )


def _ffmpeg_escape_path(path: str) -> str:
    """Escape an SRT path for the FFmpeg ``-vf subtitles=`` filter argument.

    FFmpeg's filter graph parser interprets ``\\``, ``:``, ``[``, ``]``, ``,``
    and ``;`` specially; on Windows the drive-letter colon also needs care.
    """
    p = path.replace("\\", "\\\\")
    p = p.replace(":", r"\:")
    p = p.replace("'", r"\'")
    return p


def burn_subtitles(
    video_path: str,
    srt_path: str,
    output_path: str,
    style: SubtitleStyle,
) -> str:
    """Burn an SRT onto ``video_path`` using FFmpeg ``subtitles`` filter.

    Re-encodes video (cannot stream-copy when burning); keeps audio as-is.
    """
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Source video not found: {video_path}")
    if not os.path.exists(srt_path):
        raise FileNotFoundError(f"SRT not found: {srt_path}")
    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg is required to burn subtitles")

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    force_style = _build_force_style(style)
    escaped_srt = _ffmpeg_escape_path(srt_path)
    vf = f"subtitles='{escaped_srt}':force_style='{force_style}'"

    cmd = [
        "ffmpeg",
        "-y",
        "-i", video_path,
        "-vf", vf,
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "medium",
        "-crf", "20",
        "-c:a", "copy",
        output_path,
    ]
    logger.info("🎬 Burning subtitles: %s -> %s", video_path, output_path)
    logger.debug("FFmpeg cmd: %s", " ".join(cmd))
    try:
        subprocess.run(cmd, check=True, capture_output=True)
    except subprocess.CalledProcessError as e:
        stderr = e.stderr.decode("utf-8", errors="replace") if e.stderr else ""
        logger.error("FFmpeg burn-subtitles failed: %s", stderr[-2000:])
        raise RuntimeError(f"Failed to burn subtitles: {stderr[-500:]}")
    return output_path


def burn_subtitles_for_storyboard(
    video_path: str,
    storyboard,
    output_path: str,
    style: SubtitleStyle,
    *,
    srt_dir: Optional[str] = None,
) -> str:
    """High-level wrapper: build SRT from storyboard then burn it."""
    srt_dir = srt_dir or tempfile.mkdtemp(prefix="ai_video_tool_subs_")
    srt_path = str(Path(srt_dir) / "burn_in.srt")
    build_srt_from_storyboard(storyboard.frames, srt_path)
    style.srt_path = srt_path
    return burn_subtitles(video_path, srt_path, output_path, style)
