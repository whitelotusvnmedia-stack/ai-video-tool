"""Unit tests for GeminiClient — mocks the SDK to test rotation logic."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from ai_video_tool.agents.gemini_client import (
    GeminiClient,
    GeminiConfig,
    GeminiError,
    _looks_like_quota_error,
)


def test_quota_error_detection():
    assert _looks_like_quota_error(Exception("429 quota exceeded")) is True
    assert _looks_like_quota_error(Exception("RESOURCE_EXHAUSTED")) is True
    assert _looks_like_quota_error(Exception("invalid api key")) is False


def test_config_dedups_keys():
    cfg = GeminiConfig(api_key="A", api_keys=["A", "B", "C"])
    assert cfg.all_keys() == ["A", "B", "C"]


def test_config_rejects_blanks():
    cfg = GeminiConfig(api_keys=["", "  ", "K"])
    assert cfg.all_keys() == ["K"]


@patch("ai_video_tool.agents.gemini_client.GeminiClient._make_model")
def test_rotation_on_quota(mock_make_model):
    """Key #1 hits quota → client should retry with key #2."""
    bad_model = MagicMock()
    bad_model.generate_content.side_effect = Exception("429 RESOURCE_EXHAUSTED")
    good_model = MagicMock()
    good_resp = MagicMock()
    good_resp.text = "OK response"
    good_model.generate_content.return_value = good_resp

    mock_make_model.side_effect = [bad_model, good_model]

    cfg = GeminiConfig(api_keys=["KEY1", "KEY2"], max_retries_per_key=1)
    captured: list[tuple[str, str]] = []
    client = GeminiClient(cfg, log_fn=lambda lvl, msg: captured.append((lvl, msg)))
    out = client.generate("hello")
    assert out == "OK response"
    # Should have logged a warn about key #1 quota
    assert any("Key #1" in m and lvl == "warn" for lvl, m in captured)


@patch("ai_video_tool.agents.gemini_client.GeminiClient._make_model")
def test_all_keys_exhausted(mock_make_model):
    model = MagicMock()
    model.generate_content.side_effect = Exception("network error")
    mock_make_model.return_value = model

    cfg = GeminiConfig(
        api_keys=["KEY1", "KEY2"], max_retries_per_key=1, retry_backoff=0.01
    )
    client = GeminiClient(cfg)
    with pytest.raises(GeminiError, match="thất bại sau"):
        client.generate("hi")


def test_init_requires_at_least_one_key():
    with pytest.raises(GeminiError, match="Cần ít nhất"):
        GeminiClient(GeminiConfig())
