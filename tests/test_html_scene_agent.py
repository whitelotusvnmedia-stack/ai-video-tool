"""Unit tests for HTMLSceneAgent (validation + fallback template)."""
from __future__ import annotations

import pytest

from ai_video_tool.agents.html_scene_agent import HTMLSceneAgent, HTMLValidationError
from ai_video_tool.config import AppConfig
from ai_video_tool.models import Scene


def test_fallback_template_is_complete(tmp_path):
    config = AppConfig(output_dir=tmp_path)
    agent = HTMLSceneAgent(config, gemini=None)
    scene = Scene(index=1, text="Iran gửi tín hiệu hòa bình tới Trung Đông.")
    out = agent.generate_for_scene(scene, tmp_path)
    assert out.exists()
    html = out.read_text(encoding="utf-8")
    assert html.strip().lower().startswith("<!doctype html>")
    assert "</html>" in html.lower()
    assert scene.html_path == out
    assert scene.html_ok is True


def test_validate_rejects_truncated():
    with pytest.raises(HTMLValidationError, match="cắt dở"):
        HTMLSceneAgent._validate(
            "<html><head></head><body>" + "x" * 500
        )


def test_validate_rejects_too_short():
    with pytest.raises(HTMLValidationError, match="quá ngắn"):
        HTMLSceneAgent._validate("<html></html>")


def test_validate_rejects_missing_html():
    with pytest.raises(HTMLValidationError, match="<html>"):
        HTMLSceneAgent._validate("<body>" + "x" * 300 + "</body>")


def test_clean_html_strips_fences():
    raw = "```html\n<!DOCTYPE html><html><body>hi</body></html>\n```"
    out = HTMLSceneAgent._clean_html(raw)
    assert out.startswith("<!DOCTYPE")
    assert "```" not in out
