# Copyright (C) 2025 WhiteLotus Media
# Licensed under the Apache License, Version 2.0.
"""
ElevenLabs TTS service — optional alternative to Edge-TTS for higher-quality
or cloned voices.

Lookup order for the API key (most-specific wins):

1. Explicit ``api_key`` argument to ``synthesize()``.
2. ``ELEVENLABS_API_KEY`` env var.
3. ``ELEVEN_API_KEY`` env var (some sample code uses this name).

If no key is configured we raise ``ElevenLabsUnavailable`` so the UI can
gracefully fall back to Edge-TTS.

We use the public REST endpoint
``POST /v1/text-to-speech/{voice_id}/stream`` directly via ``httpx`` so we
do **not** require the ``elevenlabs`` PyPI client — keeping the optional
dependency footprint smaller.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import httpx
from loguru import logger

ELEVENLABS_API = "https://api.elevenlabs.io/v1"


class ElevenLabsUnavailable(RuntimeError):
    """Raised when no ElevenLabs API key is configured."""


@dataclass
class ElevenLabsVoice:
    voice_id: str
    name: str
    category: Optional[str] = None
    description: Optional[str] = None
    labels: Optional[dict] = None


def _resolve_key(api_key: Optional[str]) -> str:
    """Return the API key or raise ElevenLabsUnavailable."""
    key = (
        api_key
        or os.environ.get("ELEVENLABS_API_KEY")
        or os.environ.get("ELEVEN_API_KEY")
    )
    if not key:
        raise ElevenLabsUnavailable(
            "ELEVENLABS_API_KEY is not configured. "
            "Get a key at https://elevenlabs.io and either set the env var "
            "or paste it in the AI Video Tool settings panel."
        )
    return key.strip()


def list_voices(api_key: Optional[str] = None, timeout: float = 15.0) -> List[ElevenLabsVoice]:
    """Fetch the user's ElevenLabs voice catalog (cloned + standard voices)."""
    key = _resolve_key(api_key)
    headers = {"xi-api-key": key, "Accept": "application/json"}
    logger.info("🌐 ElevenLabs: fetching voice catalog")
    try:
        with httpx.Client(timeout=timeout) as client:
            r = client.get(f"{ELEVENLABS_API}/voices", headers=headers)
        r.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(
            f"ElevenLabs voices endpoint returned {exc.response.status_code}: "
            f"{exc.response.text[:300]}"
        ) from exc
    except httpx.RequestError as exc:
        raise RuntimeError(f"ElevenLabs network error: {exc}") from exc

    voices = []
    for item in r.json().get("voices", []):
        voices.append(
            ElevenLabsVoice(
                voice_id=str(item.get("voice_id", "")),
                name=str(item.get("name", "Unnamed")),
                category=item.get("category"),
                description=item.get("description"),
                labels=item.get("labels"),
            )
        )
    logger.info(f"ElevenLabs: loaded {len(voices)} voices")
    return voices


def synthesize(
    text: str,
    voice_id: str,
    output_path: str,
    *,
    api_key: Optional[str] = None,
    model_id: str = "eleven_multilingual_v2",
    stability: float = 0.5,
    similarity_boost: float = 0.75,
    style: float = 0.0,
    use_speaker_boost: bool = True,
    output_format: str = "mp3_44100_128",
    timeout: float = 120.0,
) -> str:
    """Synthesize ``text`` with ElevenLabs and save MP3 to ``output_path``.

    Args:
        text: Text to speak. UTF-8; can include Vietnamese diacritics.
        voice_id: ElevenLabs voice id (e.g. ``"21m00Tcm4TlvDq8ikWAM"`` for "Rachel").
        output_path: Destination MP3 file.
        api_key: Override env var.
        model_id: ``eleven_multilingual_v2`` works for VI/JA/KO/TH and English.
        stability / similarity_boost / style / use_speaker_boost: Voice settings.
        output_format: MP3 / PCM / OGG; see ElevenLabs API docs.
        timeout: HTTP timeout (seconds).

    Returns:
        ``output_path``.
    """
    if not text or not text.strip():
        raise ValueError("Cannot synthesize empty text")
    if not voice_id:
        raise ValueError("voice_id is required")

    key = _resolve_key(api_key)
    headers = {
        "xi-api-key": key,
        "Accept": "audio/mpeg",
        "Content-Type": "application/json",
    }
    body = {
        "text": text,
        "model_id": model_id,
        "voice_settings": {
            "stability": float(stability),
            "similarity_boost": float(similarity_boost),
            "style": float(style),
            "use_speaker_boost": bool(use_speaker_boost),
        },
    }

    url = (
        f"{ELEVENLABS_API}/text-to-speech/{voice_id}/stream"
        f"?output_format={output_format}"
    )
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    logger.info(
        f"🎤 ElevenLabs synthesize: voice={voice_id} "
        f"len={len(text)} chars -> {output_path}"
    )
    try:
        with httpx.stream(
            "POST", url, headers=headers, json=body, timeout=timeout
        ) as response:
            response.raise_for_status()
            with open(output_path, "wb") as f:
                for chunk in response.iter_bytes():
                    if chunk:
                        f.write(chunk)
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(
            f"ElevenLabs TTS endpoint returned {exc.response.status_code}: "
            f"{exc.response.text[:500]}"
        ) from exc
    except httpx.RequestError as exc:
        raise RuntimeError(f"ElevenLabs network error: {exc}") from exc

    return output_path


def is_configured(api_key: Optional[str] = None) -> bool:
    """Cheap check used by UI to enable/disable the ElevenLabs option."""
    try:
        _resolve_key(api_key)
        return True
    except ElevenLabsUnavailable:
        return False


__all__ = [
    "ElevenLabsUnavailable",
    "ElevenLabsVoice",
    "list_voices",
    "synthesize",
    "is_configured",
]
