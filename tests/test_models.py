"""Sanity checks for the data models."""
from __future__ import annotations

from pathlib import Path

from ai_video_tool.models import Project, Scene, WordTiming


def test_scene_to_dict_handles_none():
    s = Scene(index=1, text="hi")
    d = s.to_dict()
    assert d["index"] == 1
    assert d["text"] == "hi"
    assert d["image_path"] is None
    assert d["audio_path"] is None
    assert d["word_timings"] == []


def test_word_timing_round_trip():
    w = WordTiming("hi", 0.0, 0.4)
    assert w.to_dict() == {"word": "hi", "start": 0.0, "end": 0.4}


def test_project_ensure_dirs(tmp_path: Path):
    p = Project(title="t", workspace=tmp_path / "ws")
    p.ensure_dirs()
    assert p.workspace.is_dir()
    assert p.audio_dir.is_dir()
    assert p.image_dir.is_dir()
    assert p.clip_dir.is_dir()
    assert p.subtitle_dir.is_dir()
