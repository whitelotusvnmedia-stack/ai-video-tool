"""ASS subtitle output sanity checks."""
from __future__ import annotations

from pathlib import Path

from ai_video_tool.config import AppConfig
from ai_video_tool.models import Scene, WordTiming
from ai_video_tool.render.ass_subtitles import write_ass


def test_write_ass_no_timings(tmp_path: Path):
    config = AppConfig(output_dir=tmp_path)
    scene = Scene(index=1, text="Hello world", duration=2.0)
    out = tmp_path / "scene_001.ass"
    write_ass(scene, config, out)
    text = out.read_text(encoding="utf-8")
    assert "[Script Info]" in text
    assert "Hello world" in text
    assert "Dialogue:" in text


def test_write_ass_with_karaoke(tmp_path: Path):
    config = AppConfig(output_dir=tmp_path)
    scene = Scene(
        index=2,
        text="Hello world",
        duration=2.0,
        word_timings=[
            WordTiming("Hello", 0.0, 1.0),
            WordTiming("world", 1.0, 2.0),
        ],
    )
    out = tmp_path / "scene_002.ass"
    write_ass(scene, config, out)
    text = out.read_text(encoding="utf-8")
    assert r"\kf" in text
    assert "Hello" in text
    assert "world" in text


def test_write_ass_escapes_curly_braces(tmp_path: Path):
    config = AppConfig(output_dir=tmp_path)
    scene = Scene(index=3, text="Test {weird} braces", duration=1.0)
    out = tmp_path / "scene_003.ass"
    write_ass(scene, config, out)
    text = out.read_text(encoding="utf-8")
    # Curly braces in user text must be replaced (they're ASS override blocks)
    assert "Test (weird) braces" in text
