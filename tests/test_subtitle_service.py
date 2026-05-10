# Copyright (C) 2025 WhiteLotus Media
# Licensed under the Apache License, Version 2.0.
"""Unit tests for the subtitle service (Phase B)."""

from dataclasses import dataclass
from pathlib import Path

import pytest

from ai_video_tool.services.subtitle_service import (
    SubtitleStyle,
    _build_force_style,
    _hex_to_ass,
    _seconds_to_srt_ts,
    _wrap_subtitle_text,
    build_srt_from_storyboard,
)


@dataclass
class FakeFrame:
    narration: str
    duration: float


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def test_hex_to_ass_basic():
    assert _hex_to_ass("#FFFFFF") == "&HFFFFFF"
    assert _hex_to_ass("#000000") == "&H000000"
    assert _hex_to_ass("#FF0000") == "&H0000FF"  # ASS uses BBGGRR ordering
    assert _hex_to_ass("#00FF00") == "&H00FF00"
    assert _hex_to_ass("#0000FF") == "&HFF0000"


def test_hex_to_ass_invalid_falls_back_to_white():
    assert _hex_to_ass("not-a-color") == "&HFFFFFF"
    assert _hex_to_ass("") == "&HFFFFFF"


def test_seconds_to_srt_ts_zero():
    assert _seconds_to_srt_ts(0.0) == "00:00:00,000"


def test_seconds_to_srt_ts_milliseconds():
    assert _seconds_to_srt_ts(1.234) == "00:00:01,234"


def test_seconds_to_srt_ts_minutes_and_hours():
    assert _seconds_to_srt_ts(3661.5) == "01:01:01,500"


def test_seconds_to_srt_ts_negative_clamped_to_zero():
    assert _seconds_to_srt_ts(-1.0) == "00:00:00,000"


def test_wrap_subtitle_text_short_returns_as_is():
    assert _wrap_subtitle_text("hello world") == "hello world"


def test_wrap_subtitle_text_breaks_long_lines():
    text = "a " * 50  # 100 chars of "a "
    wrapped = _wrap_subtitle_text(text, max_chars_per_line=20)
    lines = wrapped.split("\n")
    # 3-line cap
    assert len(lines) <= 3
    # Each line within limit (or single word that overflows is still kept whole)
    for line in lines:
        # Single overlong words are preserved without breaking; otherwise <= cap
        if " " in line:
            assert len(line) <= 25  # small slack for greedy boundary


# ---------------------------------------------------------------------------
# SRT builder
# ---------------------------------------------------------------------------
def test_build_srt_from_storyboard_basic(tmp_path: Path):
    frames = [
        FakeFrame("Xin chào, đây là bản tin sáng nay.", 3.5),
        FakeFrame("Tin chính: cuộc họp khẩn cấp.", 4.2),
        FakeFrame("Cảm ơn quý vị đã theo dõi.", 2.8),
    ]
    out = tmp_path / "burn.srt"
    build_srt_from_storyboard(frames, str(out))
    text = out.read_text(encoding="utf-8")

    assert "00:00:00,000 --> 00:00:03,500" in text
    assert "00:00:03,500 --> 00:00:07,700" in text
    assert "00:00:07,700 --> 00:00:10,500" in text
    assert "Xin chào" in text
    assert text.count("\n\n") >= 2  # 3 cues


def test_build_srt_skips_empty_narration_but_consumes_timeline(tmp_path: Path):
    frames = [
        FakeFrame("First cue", 2.0),
        FakeFrame("", 1.0),  # empty narration: no cue but timeline advances
        FakeFrame("Third cue", 2.0),
    ]
    out = tmp_path / "burn.srt"
    build_srt_from_storyboard(frames, str(out))
    text = out.read_text(encoding="utf-8")

    assert "00:00:00,000 --> 00:00:02,000" in text   # first
    assert "00:00:03,000 --> 00:00:05,000" in text   # third (after gap)
    assert "First cue" in text
    assert "Third cue" in text
    # Exactly two cues
    cue_starts = [line for line in text.splitlines() if line.strip().isdigit()]
    assert cue_starts == ["1", "2"]


def test_build_srt_skips_zero_duration(tmp_path: Path):
    frames = [
        FakeFrame("Hello", 0.0),
        FakeFrame("World", 1.0),
    ]
    out = tmp_path / "burn.srt"
    build_srt_from_storyboard(frames, str(out))
    text = out.read_text(encoding="utf-8")
    assert "Hello" not in text
    assert "World" in text
    assert "00:00:00,000 --> 00:00:01,000" in text


# ---------------------------------------------------------------------------
# force_style builder
# ---------------------------------------------------------------------------
def test_build_force_style_includes_all_keys():
    style = SubtitleStyle(
        font_name="Noto Sans CJK",
        font_size=52,
        primary_color="#FFE74C",
        outline_color="#222222",
        outline=2.5,
        shadow=1.5,
        bold=True,
        alignment=2,
        margin_v=70,
    )
    s = _build_force_style(style)
    assert "FontName=Noto Sans CJK" in s
    assert "FontSize=52" in s
    assert "PrimaryColour=&H4CE7FF" in s   # BBGGRR
    assert "OutlineColour=&H222222" in s
    assert "Outline=2.5" in s
    assert "Shadow=1.5" in s
    assert "Bold=-1" in s                  # libass: -1 = bold on
    assert "Alignment=2" in s
    assert "MarginV=70" in s


def test_build_force_style_bold_off():
    style = SubtitleStyle(bold=False)
    assert "Bold=0" in _build_force_style(style)


@pytest.mark.parametrize(
    "alignment,expected",
    [(2, "Alignment=2"), (5, "Alignment=5"), (8, "Alignment=8")],
)
def test_build_force_style_alignment(alignment, expected):
    style = SubtitleStyle(alignment=alignment)
    assert expected in _build_force_style(style)
