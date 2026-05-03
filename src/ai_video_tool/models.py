"""Core data models passed between agents and the render engine."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class WordTiming:
    """A single word with start/end seconds, used for karaoke-style highlighting."""

    word: str
    start: float
    end: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Scene:
    """One scene = one sentence/segment with its own audio + image + timings."""

    index: int
    text: str
    keywords: list[str] = field(default_factory=list)
    image_path: Path | None = None
    image_query: str = ""
    audio_path: Path | None = None
    duration: float = 0.0
    word_timings: list[WordTiming] = field(default_factory=list)
    video_path: Path | None = None  # rendered per-scene clip
    html_path: Path | None = None  # Design mode: AI-generated HTML scene
    visual_prompt: str = ""  # Design mode: visual description for the HTML AI

    # Per-scene status flags (used by Design mode UI badges)
    audio_ok: bool = False
    srt_ok: bool = False
    html_ok: bool = False
    video_ok: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "text": self.text,
            "keywords": self.keywords,
            "image_path": str(self.image_path) if self.image_path else None,
            "image_query": self.image_query,
            "audio_path": str(self.audio_path) if self.audio_path else None,
            "duration": self.duration,
            "word_timings": [w.to_dict() for w in self.word_timings],
            "video_path": str(self.video_path) if self.video_path else None,
            "html_path": str(self.html_path) if self.html_path else None,
            "visual_prompt": self.visual_prompt,
            "status": {
                "audio": self.audio_ok,
                "srt": self.srt_ok,
                "html": self.html_ok,
                "video": self.video_ok,
            },
        }


@dataclass
class Project:
    """Top-level container — owns workspace dirs and the scene list."""

    title: str
    workspace: Path
    scenes: list[Scene] = field(default_factory=list)
    final_video: Path | None = None

    @property
    def audio_dir(self) -> Path:
        return self.workspace / "audio"

    @property
    def image_dir(self) -> Path:
        return self.workspace / "images"

    @property
    def clip_dir(self) -> Path:
        return self.workspace / "clips"

    @property
    def subtitle_dir(self) -> Path:
        return self.workspace / "subtitles"

    @property
    def html_dir(self) -> Path:
        return self.workspace / "html"

    def ensure_dirs(self) -> None:
        for d in (
            self.workspace,
            self.audio_dir,
            self.image_dir,
            self.clip_dir,
            self.subtitle_dir,
            self.html_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "workspace": str(self.workspace),
            "scenes": [s.to_dict() for s in self.scenes],
            "final_video": str(self.final_video) if self.final_video else None,
        }
