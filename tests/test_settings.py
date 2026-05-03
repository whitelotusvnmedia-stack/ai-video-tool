"""Unit tests for UserSettings persistence."""
from __future__ import annotations

from ai_video_tool.settings import UserSettings


def test_load_missing_returns_defaults(tmp_path):
    p = tmp_path / "missing.json"
    s = UserSettings.load(p)
    assert s.gemini_keys == []
    assert s.render_mode == "fast"


def test_save_and_reload(tmp_path):
    p = tmp_path / "settings.json"
    s = UserSettings(
        gemini_keys=["AIzaABC", "AIzaDEF"],
        gemini_model="gemini-2.5-pro",
        render_mode="design",
        bgm_path="/tmp/bgm.mp3",
    )
    s.save(p)
    loaded = UserSettings.load(p)
    assert loaded.gemini_keys == ["AIzaABC", "AIzaDEF"]
    assert loaded.gemini_model == "gemini-2.5-pro"
    assert loaded.render_mode == "design"
    assert loaded.bgm_path == "/tmp/bgm.mp3"


def test_corrupt_file_falls_back(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("not json", encoding="utf-8")
    s = UserSettings.load(p)
    assert s.gemini_keys == []


def test_unknown_keys_ignored(tmp_path):
    p = tmp_path / "extra.json"
    p.write_text('{"gemini_keys": ["k1"], "totally_new_field": 42}', encoding="utf-8")
    s = UserSettings.load(p)
    assert s.gemini_keys == ["k1"]


def test_merge_into_config(tmp_path):
    from ai_video_tool.config import AppConfig
    c = AppConfig(output_dir=tmp_path)
    s = UserSettings(
        gemini_keys=["KEY1"],
        gemini_model="m",
        pexels_key="PK",
        render_mode="design",
        bgm_path="/x.mp3",
    )
    s.merge_into_config(c)
    assert c.gemini_api_key == "KEY1"
    assert c.gemini_model == "m"
    assert c.pexels_api_key == "PK"
    assert c.render_mode == "design"
    assert c.bgm_path == "/x.mp3"
