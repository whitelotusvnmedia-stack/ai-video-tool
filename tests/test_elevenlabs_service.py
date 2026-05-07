# Copyright (C) 2025 WhiteLotus Media
# Licensed under the Apache License, Version 2.0.
"""Unit tests for the ElevenLabs TTS service.

We mock out the actual network calls — only verify the request shape,
auth header handling, and error paths.
"""

from __future__ import annotations

import httpx
import pytest

from ai_video_tool.services import elevenlabs_service as eleven


def test_resolve_key_uses_explicit_arg():
    assert eleven._resolve_key("explicit-key") == "explicit-key"


def test_resolve_key_uses_env_var(monkeypatch):
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.delenv("ELEVEN_API_KEY", raising=False)
    monkeypatch.setenv("ELEVENLABS_API_KEY", "env-key-123")
    assert eleven._resolve_key(None) == "env-key-123"


def test_resolve_key_falls_back_to_eleven_api_key(monkeypatch):
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.setenv("ELEVEN_API_KEY", "fallback-key")
    assert eleven._resolve_key(None) == "fallback-key"


def test_resolve_key_strips_whitespace(monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "  spaced  ")
    monkeypatch.delenv("ELEVEN_API_KEY", raising=False)
    assert eleven._resolve_key(None) == "spaced"


def test_resolve_key_raises_when_missing(monkeypatch):
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.delenv("ELEVEN_API_KEY", raising=False)
    with pytest.raises(eleven.ElevenLabsUnavailable):
        eleven._resolve_key(None)


def test_is_configured_returns_false_when_missing(monkeypatch):
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.delenv("ELEVEN_API_KEY", raising=False)
    assert eleven.is_configured() is False


def test_is_configured_returns_true_with_env(monkeypatch):
    monkeypatch.setenv("ELEVENLABS_API_KEY", "abc")
    assert eleven.is_configured() is True


def test_synthesize_rejects_empty_text():
    with pytest.raises(ValueError):
        eleven.synthesize(
            text="   ",
            voice_id="any",
            output_path="/tmp/none.mp3",
            api_key="x",
        )


def test_synthesize_rejects_missing_voice_id():
    with pytest.raises(ValueError):
        eleven.synthesize(
            text="hello",
            voice_id="",
            output_path="/tmp/none.mp3",
            api_key="x",
        )


def test_synthesize_streams_response_to_file(tmp_path, monkeypatch):
    """Verify request shape, auth header and that response chunks land on disk."""
    captured = {}

    class FakeResponse:
        def __init__(self):
            self.status_code = 200

        def raise_for_status(self):
            return None

        def iter_bytes(self):
            yield b"AUDIO"
            yield b"DATA"

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    def fake_stream(method, url, headers=None, json=None, timeout=None):
        captured["method"] = method
        captured["url"] = url
        captured["headers"] = headers
        captured["json"] = json
        return FakeResponse()

    monkeypatch.setattr(eleven.httpx, "stream", fake_stream)

    out = tmp_path / "voice.mp3"
    result = eleven.synthesize(
        text="Xin chào",
        voice_id="abc123",
        output_path=str(out),
        api_key="key-secret",
        model_id="eleven_multilingual_v2",
        stability=0.4,
    )

    assert result == str(out)
    assert out.read_bytes() == b"AUDIODATA"
    assert captured["method"] == "POST"
    assert "abc123" in captured["url"]
    assert captured["headers"]["xi-api-key"] == "key-secret"
    assert captured["json"]["text"] == "Xin chào"
    assert captured["json"]["model_id"] == "eleven_multilingual_v2"
    assert captured["json"]["voice_settings"]["stability"] == 0.4


def test_synthesize_wraps_http_error(tmp_path, monkeypatch):
    class FakeResponse:
        status_code = 401
        text = "unauthorized"

        def raise_for_status(self):
            request = httpx.Request("POST", "http://example")
            response = httpx.Response(401, text="unauthorized", request=request)
            raise httpx.HTTPStatusError("401", request=request, response=response)

        def iter_bytes(self):
            return iter([])

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    monkeypatch.setattr(
        eleven.httpx, "stream", lambda *a, **k: FakeResponse()
    )

    with pytest.raises(RuntimeError, match="401"):
        eleven.synthesize(
            text="hi",
            voice_id="v",
            output_path=str(tmp_path / "x.mp3"),
            api_key="k",
        )
