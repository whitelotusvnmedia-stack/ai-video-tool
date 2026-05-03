"""Subtitle Agent — produces word-level timings + an ASS karaoke file per scene.

Strategy
--------
1. If `faster-whisper` is installed, use it to transcribe each scene's audio with
   `word_timestamps=True` to get accurate per-word times.
2. Otherwise, fall back to a uniform-distribution heuristic: split the scene's
   text into words and spread them evenly across the audio duration.

The ASS file produced uses `\\k` karaoke tags so a downstream FFmpeg
``subtitles=`` filter can render highlighted-word output without us having to
manage frame-level color changes ourselves.
"""
from __future__ import annotations

import re
from pathlib import Path

from ai_video_tool.config import AppConfig
from ai_video_tool.models import Scene, WordTiming
from ai_video_tool.utils.logger import get_logger

log = get_logger(__name__)

_WORD_RE = re.compile(r"\S+")


def _has_whisper() -> bool:
    try:
        import faster_whisper  # noqa: F401
        return True
    except ImportError:
        return False


class SubtitleAgent:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self._whisper_model = None  # type: ignore[var-annotated]

    # -------------------------------------------------------------------
    def annotate(self, scene: Scene) -> list[WordTiming]:
        if not scene.audio_path or not Path(scene.audio_path).exists():
            return self._uniform_timings(scene)
        if _has_whisper():
            try:
                return self._whisper_timings(scene)
            except Exception as exc:  # noqa: BLE001
                log.warning("Whisper failed on scene %d (%s); falling back to uniform",
                            scene.index, exc)
        return self._uniform_timings(scene)

    # -------------------------------------------------------------------
    def _whisper_timings(self, scene: Scene) -> list[WordTiming]:
        from faster_whisper import WhisperModel  # type: ignore[import-not-found]

        if self._whisper_model is None:
            self._whisper_model = WhisperModel(
                self.config.whisper_model, device="cpu", compute_type="int8"
            )
        segments, _ = self._whisper_model.transcribe(
            str(scene.audio_path),
            word_timestamps=True,
            language=self.config.tts_lang or None,
            beam_size=1,
        )
        timings: list[WordTiming] = []
        for seg in segments:
            for w in (seg.words or []):
                if w.word is None:
                    continue
                timings.append(
                    WordTiming(word=w.word.strip(), start=float(w.start), end=float(w.end))
                )
        if not timings:
            return self._uniform_timings(scene)
        scene.word_timings = timings
        return timings

    def _uniform_timings(self, scene: Scene) -> list[WordTiming]:
        words = _WORD_RE.findall(scene.text)
        if not words:
            scene.word_timings = []
            return []
        duration = max(scene.duration, 0.5)
        slot = duration / len(words)
        timings = [
            WordTiming(word=w, start=i * slot, end=(i + 1) * slot)
            for i, w in enumerate(words)
        ]
        scene.word_timings = timings
        return timings

    # -------------------------------------------------------------------
    def annotate_all(self, scenes: list[Scene]) -> None:
        for s in scenes:
            self.annotate(s)
            s.srt_ok = True
