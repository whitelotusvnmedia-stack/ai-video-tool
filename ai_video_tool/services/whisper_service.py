# Copyright (C) 2025 WhiteLotus Media
# Licensed under the Apache License, Version 2.0.
"""
Whisper-based word-level karaoke service.

Pipeline:

1. Caller provides a list of (audio_path, narration_text, scene_offset)
   tuples — typically one per storyboard frame.
2. We transcribe each audio with `openai-whisper` (or
   `faster-whisper` if available) using ``word_timestamps=True``.
3. Word offsets are added to ``scene_offset`` so timings line up with the
   final concatenated video.
4. We emit an ASS file with karaoke ``\\k`` tags so each word lights up as
   it's spoken — same effect as TikTok / Reels caption highlight.

Both Whisper packages are optional: if neither is installed we raise a
clear ``WhisperUnavailable`` so the UI can show "install whisper to enable
karaoke" instead of crashing.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

from loguru import logger


class WhisperUnavailable(RuntimeError):
    """Raised when neither openai-whisper nor faster-whisper is importable."""


# ---------------------------------------------------------------------------
# Word timing
# ---------------------------------------------------------------------------
@dataclass
class WordTiming:
    """A single word with absolute start/end times (seconds, video-timeline)."""

    text: str
    start: float
    end: float

    def with_offset(self, offset: float) -> "WordTiming":
        return WordTiming(
            text=self.text,
            start=max(0.0, self.start + offset),
            end=max(0.0, self.end + offset),
        )


@dataclass
class KaraokeStyle:
    """Karaoke ASS style overrides."""

    font_name: str = "Arial"
    font_size: int = 56
    primary_color: str = "#FFFFFF"      # Inactive word color
    highlight_color: str = "#FFE74C"    # Currently spoken word
    outline_color: str = "#000000"
    outline: float = 2.5
    shadow: float = 1.0
    bold: bool = True
    alignment: int = 2  # bottom-center
    margin_v: int = 90


# ---------------------------------------------------------------------------
# Whisper backend selection
# ---------------------------------------------------------------------------
def _detect_backend() -> str:
    """Return ``"faster-whisper"`` / ``"openai-whisper"`` / raise."""
    try:
        import faster_whisper  # type: ignore  # noqa: F401
        return "faster-whisper"
    except ImportError:
        pass
    try:
        import whisper  # type: ignore  # noqa: F401
        return "openai-whisper"
    except ImportError as exc:
        raise WhisperUnavailable(
            "Neither faster-whisper nor openai-whisper is installed. "
            "Install with: pip install faster-whisper  (recommended)"
        ) from exc


def transcribe_words(
    audio_path: str,
    *,
    model_size: str = "base",
    language: Optional[str] = None,
    backend: Optional[str] = None,
) -> List[WordTiming]:
    """Run Whisper on a single audio file with word-level timestamps.

    Args:
        audio_path: WAV/MP3/M4A file.
        model_size: ``tiny``/``base``/``small``/``medium``/``large``.
        language: ISO-639-1 code (e.g. ``"vi"``, ``"en"``); auto-detect if None.
        backend: Force a specific backend; auto-detect when None.

    Returns:
        List of WordTiming with **audio-relative** start/end times.
    """
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    chosen = backend or _detect_backend()
    logger.info(f"🗣 Whisper transcribing {audio_path} (backend={chosen}, model={model_size})")

    if chosen == "faster-whisper":
        from faster_whisper import WhisperModel  # type: ignore

        model = WhisperModel(model_size, device="cpu", compute_type="int8")
        segments, _ = model.transcribe(
            audio_path,
            word_timestamps=True,
            language=language,
        )
        words: List[WordTiming] = []
        for seg in segments:
            for w in (seg.words or []):
                if w.word is None:
                    continue
                words.append(
                    WordTiming(
                        text=w.word.strip(),
                        start=float(w.start),
                        end=float(w.end),
                    )
                )
        return words

    # openai-whisper
    import whisper  # type: ignore

    model = whisper.load_model(model_size)
    result = model.transcribe(
        audio_path,
        word_timestamps=True,
        language=language,
        verbose=False,
    )
    words = []
    for seg in result.get("segments", []):
        for w in seg.get("words", []):
            words.append(
                WordTiming(
                    text=str(w.get("word", "")).strip(),
                    start=float(w.get("start", 0.0)),
                    end=float(w.get("end", 0.0)),
                )
            )
    return words


# ---------------------------------------------------------------------------
# ASS authoring
# ---------------------------------------------------------------------------
def _hex_to_ass_color(color: str) -> str:
    """``#RRGGBB`` → libass ``&H00BBGGRR`` (alpha=00)."""
    color = color.strip().lstrip("#")
    if len(color) != 6:
        return "&H00FFFFFF"
    r, g, b = color[0:2], color[2:4], color[4:6]
    return f"&H00{b.upper()}{g.upper()}{r.upper()}"


def _seconds_to_ass_ts(value: float) -> str:
    """Format ``seconds`` as ASS time ``H:MM:SS.cc`` (centiseconds)."""
    if value < 0:
        value = 0.0
    hours = int(value // 3600)
    minutes = int((value % 3600) // 60)
    seconds = value % 60
    whole = int(seconds)
    cs = int(round((seconds - whole) * 100))
    if cs >= 100:
        cs = 99
    return f"{hours}:{minutes:02d}:{whole:02d}.{cs:02d}"


def build_karaoke_ass(
    words: Iterable[WordTiming],
    output_path: str,
    *,
    style: Optional[KaraokeStyle] = None,
    play_res_x: int = 1920,
    play_res_y: int = 1080,
    line_max_words: int = 8,
) -> str:
    """Emit a karaoke-style ASS file from word timings.

    The script groups words into "lines" of up to ``line_max_words`` to avoid
    a wall of text — each line is one Dialogue event. Inside each line the
    currently-spoken word is highlighted via the ``\\k`` (karaoke) tag and
    a custom ``{\\1c&H...}`` colour override.

    Args:
        words: WordTiming entries with **video-timeline** absolute times.
        output_path: Where the .ass file is written.
        style: KaraokeStyle (defaults applied if None).
        play_res_x / play_res_y: Reference resolution (libass scales).
        line_max_words: Group size.

    Returns:
        ``output_path``.
    """
    style = style or KaraokeStyle()
    fill = _hex_to_ass_color(style.primary_color)
    highlight = _hex_to_ass_color(style.highlight_color)
    outline = _hex_to_ass_color(style.outline_color)
    bold_flag = -1 if style.bold else 0

    # ASS Header ----------------------------------------------------------
    header = (
        "[Script Info]\n"
        "; Generated by ai_video_tool whisper_service\n"
        "ScriptType: v4.00+\n"
        "WrapStyle: 0\n"
        f"PlayResX: {play_res_x}\n"
        f"PlayResY: {play_res_y}\n"
        "ScaledBorderAndShadow: yes\n"
        "\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
        "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,{style.font_name},{style.font_size},"
        f"{fill},{highlight},{outline},&H00000000,"
        f"{bold_flag},0,0,0,100,100,0,0,1,"
        f"{style.outline:.1f},{style.shadow:.1f},"
        f"{style.alignment},20,20,{style.margin_v},1\n"
        "\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
        "Effect, Text\n"
    )

    # Dialogue events ------------------------------------------------------
    word_list = [w for w in words if (w.text or "").strip()]
    lines: List[str] = []

    for line_words in _chunk(word_list, line_max_words):
        if not line_words:
            continue
        line_start = line_words[0].start
        line_end = line_words[-1].end
        if line_end <= line_start:
            line_end = line_start + 0.5

        parts: List[str] = []
        prev_end = line_start
        for w in line_words:
            # Insert a silent gap karaoke tag if the next word starts after
            # the previous ended (so the line doesn't sweep ahead).
            gap = max(0.0, w.start - prev_end)
            if gap > 0.05:
                parts.append(f"{{\\k{int(round(gap * 100))}}}")
            duration_cs = max(1, int(round((w.end - w.start) * 100)))
            # \kf = fill-from-left highlight; nicer than plain \k.
            parts.append(
                f"{{\\kf{duration_cs}\\1c{highlight}}}"
                f"{w.text} "
                f"{{\\1c{fill}}}"
            )
            prev_end = w.end
        text = "".join(parts).rstrip()
        lines.append(
            f"Dialogue: 0,{_seconds_to_ass_ts(line_start)},"
            f"{_seconds_to_ass_ts(line_end)},Default,,0,0,0,,{text}"
        )

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(header)
        f.write("\n".join(lines))
        f.write("\n")
    logger.info(f"📝 Karaoke ASS written: {output_path} ({len(lines)} lines)")
    return output_path


def _chunk(seq: List[WordTiming], size: int) -> Iterable[List[WordTiming]]:
    if size <= 0:
        size = 8
    for i in range(0, len(seq), size):
        yield seq[i : i + size]


def transcribe_storyboard_to_ass(
    audio_offsets: Iterable[Tuple[str, float]],
    output_ass_path: str,
    *,
    language: Optional[str] = None,
    model_size: str = "base",
    style: Optional[KaraokeStyle] = None,
) -> str:
    """High-level helper: transcribe each audio + offset and emit one ASS.

    Args:
        audio_offsets: Iterable of ``(audio_path, scene_offset_seconds)`` —
            typically built from ``[(frame.audio_path, cumulative)]`` over
            a Storyboard.
        output_ass_path: Where the karaoke ASS lands.
        language / model_size: forwarded to ``transcribe_words``.
        style: KaraokeStyle overrides.

    Returns:
        ``output_ass_path``.
    """
    all_words: List[WordTiming] = []
    for audio_path, offset in audio_offsets:
        if not audio_path or not os.path.exists(audio_path):
            logger.warning(f"Karaoke: skipping missing audio {audio_path!r}")
            continue
        words = transcribe_words(
            audio_path, model_size=model_size, language=language
        )
        for w in words:
            all_words.append(w.with_offset(offset))
    return build_karaoke_ass(all_words, output_ass_path, style=style)


__all__ = [
    "WhisperUnavailable",
    "WordTiming",
    "KaraokeStyle",
    "transcribe_words",
    "build_karaoke_ass",
    "transcribe_storyboard_to_ass",
]
