# Copyright (C) 2025 WhiteLotus Media
# Licensed under the Apache License, Version 2.0.
"""Smoke tests for ``apply_branding_post_processing`` argument plumbing."""

from pathlib import Path
from unittest.mock import patch

import pytest

from ai_video_tool.pipelines.linear import apply_branding_post_processing


def _touch(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x00")
    return str(path)


# ---------------------------------------------------------------------------
# Early-return short circuit
# ---------------------------------------------------------------------------
def test_returns_input_path_when_nothing_enabled(tmp_path: Path):
    src = _touch(tmp_path / "main.mp4")
    out = apply_branding_post_processing(src, params={})
    assert out == src


def test_returns_input_path_when_logo_enabled_but_no_path(tmp_path: Path):
    src = _touch(tmp_path / "main.mp4")
    out = apply_branding_post_processing(src, params={"logo_enabled": True})
    assert out == src


# ---------------------------------------------------------------------------
# Subtitle path delegates to subtitle_service
# ---------------------------------------------------------------------------
class _FakeStoryboard:
    def __init__(self, frames):
        self.frames = frames


@pytest.fixture
def fake_storyboard():
    class F:
        narration = "hi"
        duration = 1.0

    return _FakeStoryboard([F(), F()])


def test_subtitles_enabled_invokes_burn(tmp_path: Path, fake_storyboard):
    src = _touch(tmp_path / "main.mp4")
    params = {
        "subtitles_enabled": True,
        "subtitle_font_name": "DejaVu Sans",
        "subtitle_font_size": 40,
    }

    def fake_burn(video_path, storyboard, output_path, style, srt_dir=None):
        assert style.enabled is True
        assert style.font_name == "DejaVu Sans"
        assert style.font_size == 40
        assert storyboard is fake_storyboard
        Path(output_path).write_bytes(b"\x00")
        return output_path

    with patch(
        "ai_video_tool.services.subtitle_service.burn_subtitles_for_storyboard",
        side_effect=fake_burn,
    ) as mock_burn:
        out = apply_branding_post_processing(
            src, params=params, storyboard=fake_storyboard, task_dir=str(tmp_path)
        )
    assert mock_burn.called
    assert Path(out).exists()


def test_subtitles_skipped_when_storyboard_missing(tmp_path: Path):
    src = _touch(tmp_path / "main.mp4")
    out = apply_branding_post_processing(
        src, params={"subtitles_enabled": True}, storyboard=None
    )
    assert out == src


# ---------------------------------------------------------------------------
# Multi-aspect path delegates to VideoService.export_aspect_variant
# ---------------------------------------------------------------------------
def test_multi_aspect_calls_export_for_each_target(tmp_path: Path):
    src = _touch(tmp_path / "main.mp4")
    params = {
        "multi_aspect_enabled": True,
        "multi_aspect_targets": ["9:16", "16:9", "1:1"],
        "multi_aspect_background": "blur",
    }

    captured = []

    def fake_export(self, video, output, target_aspect, target_width=None,
                    target_height=None, background="blur"):
        captured.append((target_aspect, output, background))
        Path(output).write_bytes(b"\x00")
        return output

    with patch(
        "ai_video_tool.services.video.VideoService.export_aspect_variant",
        new=fake_export,
    ):
        apply_branding_post_processing(src, params=params)

    aspects = sorted(c[0] for c in captured)
    # NB: lexicographic sort of '16:9' '1:1' '9:16' -> ':' (0x3A) > '6' (0x36)
    assert aspects == ["16:9", "1:1", "9:16"]
    for aspect, output, background in captured:
        assert background == "blur"
        slug = aspect.replace(":", "x")
        assert output.endswith(f"main_{slug}.mp4")


def test_multi_aspect_handles_per_variant_failure(tmp_path: Path):
    src = _touch(tmp_path / "main.mp4")
    params = {
        "multi_aspect_enabled": True,
        "multi_aspect_targets": ["16:9", "1:1"],
    }

    calls = []

    def fake_export(self, video, output, target_aspect, target_width=None,
                    target_height=None, background="blur"):
        calls.append(target_aspect)
        if target_aspect == "16:9":
            raise RuntimeError("simulated FFmpeg crash")
        Path(output).write_bytes(b"\x00")
        return output

    with patch(
        "ai_video_tool.services.video.VideoService.export_aspect_variant",
        new=fake_export,
    ):
        # Should not raise even though 16:9 fails
        apply_branding_post_processing(src, params=params)

    # Both aspects attempted (lexicographic sort: '16:9' < '1:1')
    assert sorted(calls) == ["16:9", "1:1"]
