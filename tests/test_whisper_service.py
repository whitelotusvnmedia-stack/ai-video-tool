# Copyright (C) 2025 WhiteLotus Media
# Licensed under the Apache License, Version 2.0.
"""Unit tests for whisper_service ASS generation helpers.

Whisper transcription itself is **not** exercised here (it requires the
optional `faster-whisper` / `openai-whisper` package and downloads a model);
we only test the pure-Python ASS authoring path with synthetic word
timings.
"""

from __future__ import annotations

from ai_video_tool.services.whisper_service import (
    KaraokeStyle,
    WordTiming,
    _hex_to_ass_color,
    _seconds_to_ass_ts,
    build_karaoke_ass,
)


# ---------------------------------------------------------------------------
# colour conversion
# ---------------------------------------------------------------------------
def test_hex_to_ass_white():
    assert _hex_to_ass_color("#FFFFFF") == "&H00FFFFFF"


def test_hex_to_ass_red_swaps_channels():
    # Red in hex should become BBGGRR=0000FF in ASS
    assert _hex_to_ass_color("#FF0000") == "&H000000FF"


def test_hex_to_ass_yellow_highlight():
    # #FFE74C -> BBGGRR = 4CE7FF
    assert _hex_to_ass_color("#FFE74C") == "&H004CE7FF"


def test_hex_to_ass_handles_missing_hash_and_lowercase():
    assert _hex_to_ass_color("ffe74c") == "&H004CE7FF"


def test_hex_to_ass_falls_back_on_bad_input():
    assert _hex_to_ass_color("not-a-color") == "&H00FFFFFF"


# ---------------------------------------------------------------------------
# timestamp formatting
# ---------------------------------------------------------------------------
def test_seconds_to_ass_ts_zero():
    assert _seconds_to_ass_ts(0) == "0:00:00.00"


def test_seconds_to_ass_ts_minute():
    assert _seconds_to_ass_ts(65.25) == "0:01:05.25"


def test_seconds_to_ass_ts_hour():
    assert _seconds_to_ass_ts(3725.10) == "1:02:05.10"


def test_seconds_to_ass_ts_clamps_centiseconds():
    # 0.999s rounds up to whole-second + cs=99 (avoid cs==100 bug).
    out = _seconds_to_ass_ts(0.999)
    assert out in {"0:00:01.00", "0:00:00.99"}


def test_seconds_to_ass_ts_clamps_negative():
    assert _seconds_to_ass_ts(-1) == "0:00:00.00"


# ---------------------------------------------------------------------------
# build_karaoke_ass
# ---------------------------------------------------------------------------
def _sample_words():
    return [
        WordTiming("Hello", 0.0, 0.4),
        WordTiming("world", 0.5, 0.9),
        WordTiming("we", 1.0, 1.1),
        WordTiming("are", 1.1, 1.3),
        WordTiming("testing", 1.3, 1.8),
    ]


def test_build_karaoke_ass_writes_file(tmp_path):
    out = tmp_path / "k.ass"
    build_karaoke_ass(_sample_words(), str(out))
    assert out.exists()
    content = out.read_text(encoding="utf-8")
    assert "[V4+ Styles]" in content
    assert "[Events]" in content
    assert "Hello " in content


def test_build_karaoke_ass_emits_dialogue_events(tmp_path):
    out = tmp_path / "k.ass"
    build_karaoke_ass(_sample_words(), str(out))
    content = out.read_text(encoding="utf-8")
    dialogue_lines = [
        line for line in content.splitlines() if line.startswith("Dialogue:")
    ]
    assert len(dialogue_lines) >= 1
    # Karaoke fill tag must appear inside the events.
    assert "\\kf" in content


def test_build_karaoke_ass_groups_by_line_max_words(tmp_path):
    words = [
        WordTiming(f"w{i}", float(i) * 0.2, float(i) * 0.2 + 0.18)
        for i in range(20)
    ]
    out = tmp_path / "k.ass"
    build_karaoke_ass(words, str(out), line_max_words=5)
    dialogue_lines = [
        line
        for line in out.read_text(encoding="utf-8").splitlines()
        if line.startswith("Dialogue:")
    ]
    # 20 words / 5 per line = 4 dialogue lines
    assert len(dialogue_lines) == 4


def test_build_karaoke_ass_filters_empty_words(tmp_path):
    words = [
        WordTiming("real", 0.0, 0.5),
        WordTiming("", 0.5, 0.5),
        WordTiming("   ", 0.5, 0.6),
        WordTiming("end", 0.6, 1.0),
    ]
    out = tmp_path / "k.ass"
    build_karaoke_ass(words, str(out))
    content = out.read_text(encoding="utf-8")
    assert "real " in content
    assert "end " in content


def test_build_karaoke_ass_uses_custom_style(tmp_path):
    out = tmp_path / "k.ass"
    style = KaraokeStyle(
        font_name="Roboto",
        font_size=80,
        primary_color="#00FF00",
        highlight_color="#FF00FF",
    )
    build_karaoke_ass(_sample_words(), str(out), style=style)
    content = out.read_text(encoding="utf-8")
    assert "Roboto" in content
    assert ",80," in content  # font_size in style row


# ---------------------------------------------------------------------------
# WordTiming.with_offset
# ---------------------------------------------------------------------------
def test_word_timing_with_offset_shifts_times():
    w = WordTiming("hi", 1.0, 1.5)
    shifted = w.with_offset(10.0)
    assert shifted.start == 11.0
    assert shifted.end == 11.5


def test_word_timing_with_offset_clamps_negative():
    w = WordTiming("hi", 1.0, 1.5)
    shifted = w.with_offset(-5.0)
    assert shifted.start == 0.0
    assert shifted.end == 0.0
