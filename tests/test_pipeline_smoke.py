"""Smoke test that exercises the non-network parts of the pipeline."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from ai_video_tool.agents.asset_agent import AssetAgent
from ai_video_tool.agents.subtitle_agent import SubtitleAgent
from ai_video_tool.config import AppConfig
from ai_video_tool.models import Scene


def test_asset_agent_placeholder(tmp_path: Path):
    config = AppConfig(output_dir=tmp_path, image_provider="placeholder")
    agent = AssetAgent(config)
    scene = Scene(index=1, text="Hello world", image_query="hello world")
    out = agent.fetch_for_scene(scene, tmp_path)
    assert out.exists()
    assert out.suffix == ".jpg"
    assert out.stat().st_size > 1000


def test_asset_agent_falls_back_when_pexels_fails(tmp_path: Path):
    config = AppConfig(
        output_dir=tmp_path, image_provider="pexels", pexels_api_key="bogus"
    )
    agent = AssetAgent(config)
    scene = Scene(index=1, text="Test", image_query="test")
    with patch.object(agent._session, "get") as mock_get:
        mock_get.side_effect = RuntimeError("network down")
        out = agent.fetch_for_scene(scene, tmp_path)
    assert out.exists()  # placeholder fallback


def test_subtitle_agent_uniform_timings():
    config = AppConfig()
    agent = SubtitleAgent(config)
    scene = Scene(index=1, text="one two three four", duration=4.0)
    timings = agent._uniform_timings(scene)
    assert len(timings) == 4
    assert timings[0].start == pytest.approx(0.0)
    assert timings[-1].end == pytest.approx(4.0, abs=0.01)


def test_subtitle_agent_handles_empty_text():
    config = AppConfig()
    agent = SubtitleAgent(config)
    scene = Scene(index=1, text="", duration=1.0)
    timings = agent._uniform_timings(scene)
    assert timings == []
