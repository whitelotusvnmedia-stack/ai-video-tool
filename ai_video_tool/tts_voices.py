# Copyright (C) 2025 AIDC-AI
# Modifications (C) 2025-2026 WhiteLotus Media
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#     http://www.apache.org/licenses/LICENSE-2.0
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
TTS Voice Configuration

Provides Edge TTS voice presets. The list is dynamically populated from
``edge_tts.list_voices()`` so that all ~400 voices across ~80 locales
(including vi-VN, ja-JP, ko-KR, th-TH, id-ID, ar-SA, hi-IN and many
others) become available without code changes when Microsoft adds new
voices.

A curated bilingual fallback list (Chinese/English/major languages) is
embedded so the UI still works offline and on first launch before the
network catalog has been fetched. The cache is persisted to
``~/.ai_video_tool/edge_voices_cache.json`` for 7 days.

The module-level ``EDGE_TTS_VOICES`` symbol stays a list so existing
code that does ``from ai_video_tool.tts_voices import EDGE_TTS_VOICES``
keeps working - we mutate the list in-place after the catalog is
loaded.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from loguru import logger

# Locale codes that get a friendly display name in the UI dropdown.
# Anything not listed falls back to the raw locale code.
_LOCALE_NAMES: Dict[str, str] = {
    "zh-CN": "Chinese (Mandarin)",
    "zh-HK": "Chinese (Cantonese, HK)",
    "zh-TW": "Chinese (Taiwan)",
    "en-US": "English (US)",
    "en-GB": "English (UK)",
    "en-AU": "English (Australia)",
    "en-CA": "English (Canada)",
    "en-IN": "English (India)",
    "vi-VN": "Vietnamese",
    "ja-JP": "Japanese",
    "ko-KR": "Korean",
    "th-TH": "Thai",
    "id-ID": "Indonesian",
    "ms-MY": "Malay",
    "fil-PH": "Filipino",
    "hi-IN": "Hindi",
    "bn-IN": "Bengali (India)",
    "ta-IN": "Tamil (India)",
    "te-IN": "Telugu (India)",
    "ur-PK": "Urdu (Pakistan)",
    "ar-SA": "Arabic (Saudi Arabia)",
    "ar-EG": "Arabic (Egypt)",
    "fa-IR": "Persian (Iran)",
    "he-IL": "Hebrew",
    "tr-TR": "Turkish",
    "ru-RU": "Russian",
    "uk-UA": "Ukrainian",
    "pl-PL": "Polish",
    "cs-CZ": "Czech",
    "sk-SK": "Slovak",
    "hu-HU": "Hungarian",
    "ro-RO": "Romanian",
    "bg-BG": "Bulgarian",
    "el-GR": "Greek",
    "fr-FR": "French",
    "fr-CA": "French (Canada)",
    "de-DE": "German",
    "it-IT": "Italian",
    "es-ES": "Spanish (Spain)",
    "es-MX": "Spanish (Mexico)",
    "pt-PT": "Portuguese (Portugal)",
    "pt-BR": "Portuguese (Brazil)",
    "nl-NL": "Dutch",
    "sv-SE": "Swedish",
    "no-NO": "Norwegian",
    "da-DK": "Danish",
    "fi-FI": "Finnish",
    "is-IS": "Icelandic",
    "sw-KE": "Swahili (Kenya)",
    "af-ZA": "Afrikaans",
}


# Curated minimum-viable fallback that covers the major locales the UI
# was originally shipped with PLUS the ones we explicitly promised to
# add (Vietnamese, Japanese, Thai, Indonesian, Hindi, Arabic). Used
# only when ``edge_tts.list_voices()`` cannot reach the network.
_FALLBACK_VOICES: List[Dict[str, Any]] = [
    # Vietnamese (added by WhiteLotus Media fork)
    {"id": "vi-VN-HoaiMyNeural", "locale": "vi-VN", "gender": "female"},
    {"id": "vi-VN-NamMinhNeural", "locale": "vi-VN", "gender": "male"},
    # Chinese
    {"id": "zh-CN-XiaoxiaoNeural", "locale": "zh-CN", "gender": "female"},
    {"id": "zh-CN-XiaoyiNeural", "locale": "zh-CN", "gender": "female"},
    {"id": "zh-CN-YunjianNeural", "locale": "zh-CN", "gender": "male"},
    {"id": "zh-CN-YunxiNeural", "locale": "zh-CN", "gender": "male"},
    {"id": "zh-CN-YunyangNeural", "locale": "zh-CN", "gender": "male"},
    # English (US/GB)
    {"id": "en-US-AriaNeural", "locale": "en-US", "gender": "female"},
    {"id": "en-US-GuyNeural", "locale": "en-US", "gender": "male"},
    {"id": "en-US-JennyNeural", "locale": "en-US", "gender": "female"},
    {"id": "en-GB-SoniaNeural", "locale": "en-GB", "gender": "female"},
    {"id": "en-GB-RyanNeural", "locale": "en-GB", "gender": "male"},
    # Japanese
    {"id": "ja-JP-NanamiNeural", "locale": "ja-JP", "gender": "female"},
    {"id": "ja-JP-KeitaNeural", "locale": "ja-JP", "gender": "male"},
    # Korean
    {"id": "ko-KR-SunHiNeural", "locale": "ko-KR", "gender": "female"},
    {"id": "ko-KR-InJoonNeural", "locale": "ko-KR", "gender": "male"},
    # Thai
    {"id": "th-TH-PremwadeeNeural", "locale": "th-TH", "gender": "female"},
    {"id": "th-TH-NiwatNeural", "locale": "th-TH", "gender": "male"},
    # Indonesian
    {"id": "id-ID-GadisNeural", "locale": "id-ID", "gender": "female"},
    {"id": "id-ID-ArdiNeural", "locale": "id-ID", "gender": "male"},
    # Hindi
    {"id": "hi-IN-SwaraNeural", "locale": "hi-IN", "gender": "female"},
    {"id": "hi-IN-MadhurNeural", "locale": "hi-IN", "gender": "male"},
    # Arabic
    {"id": "ar-SA-ZariyahNeural", "locale": "ar-SA", "gender": "female"},
    {"id": "ar-SA-HamedNeural", "locale": "ar-SA", "gender": "male"},
    # French / German / Spanish / Russian / Portuguese / Turkish (kept
    # from upstream Pixelle-Video defaults)
    {"id": "fr-FR-DeniseNeural", "locale": "fr-FR", "gender": "female"},
    {"id": "fr-FR-HenriNeural", "locale": "fr-FR", "gender": "male"},
    {"id": "de-DE-KatjaNeural", "locale": "de-DE", "gender": "female"},
    {"id": "de-DE-ConradNeural", "locale": "de-DE", "gender": "male"},
    {"id": "es-ES-ElviraNeural", "locale": "es-ES", "gender": "female"},
    {"id": "es-ES-AlvaroNeural", "locale": "es-ES", "gender": "male"},
    {"id": "ru-RU-SvetlanaNeural", "locale": "ru-RU", "gender": "female"},
    {"id": "ru-RU-DmitryNeural", "locale": "ru-RU", "gender": "male"},
    {"id": "pt-PT-RaquelNeural", "locale": "pt-PT", "gender": "female"},
    {"id": "pt-PT-DuarteNeural", "locale": "pt-PT", "gender": "male"},
    {"id": "tr-TR-EmelNeural", "locale": "tr-TR", "gender": "female"},
    {"id": "tr-TR-AhmetNeural", "locale": "tr-TR", "gender": "male"},
]


# Cache file path
_CACHE_DIR = Path(os.path.expanduser("~/.ai_video_tool"))
_CACHE_FILE = _CACHE_DIR / "edge_voices_cache.json"
_CACHE_TTL_SECONDS = 7 * 24 * 3600  # 7 days


def _augment_voice(voice: Dict[str, Any]) -> Dict[str, Any]:
    """Add the legacy ``label_key`` field expected by older callers."""
    voice = dict(voice)
    voice.setdefault("label_key", f"tts.voice.{voice['id']}")
    voice.setdefault(
        "locale_label",
        _LOCALE_NAMES.get(voice.get("locale", ""), voice.get("locale", "")),
    )
    return voice


def _read_cached_voices() -> Optional[List[Dict[str, Any]]]:
    try:
        if not _CACHE_FILE.exists():
            return None
        if time.time() - _CACHE_FILE.stat().st_mtime > _CACHE_TTL_SECONDS:
            return None
        data = json.loads(_CACHE_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list) and data:
            return data
    except Exception as exc:
        logger.debug(f"Edge voice cache read failed: {exc}")
    return None


def _write_cached_voices(voices: List[Dict[str, Any]]) -> None:
    try:
        _CACHE_DIR.mkdir(parents=True, exist_ok=True)
        _CACHE_FILE.write_text(
            json.dumps(voices, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except Exception as exc:
        logger.debug(f"Edge voice cache write failed: {exc}")


async def _fetch_voices_async() -> List[Dict[str, Any]]:
    """Pull the live voice catalog from edge-tts."""
    import edge_tts as edge_tts_sdk  # local import to avoid hard dep at import time

    raw_voices = await edge_tts_sdk.list_voices()
    parsed: List[Dict[str, Any]] = []
    for v in raw_voices:
        short_name = v.get("ShortName") or v.get("Name")
        if not short_name:
            continue
        parsed.append(
            _augment_voice(
                {
                    "id": short_name,
                    "locale": v.get("Locale", ""),
                    "gender": (v.get("Gender") or "").lower(),
                    "friendly_name": v.get("FriendlyName", ""),
                }
            )
        )
    parsed.sort(key=lambda x: (x["locale"], x["id"]))
    return parsed


def _refresh_voices_blocking() -> List[Dict[str, Any]]:
    """Synchronously fetch & cache the catalog. Falls back on errors."""
    try:
        # `asyncio.run` cannot be called from inside a running loop.
        # If we're called from one, defer to the cached / fallback list.
        try:
            asyncio.get_running_loop()
            in_loop = True
        except RuntimeError:
            in_loop = False
        if in_loop:
            return []
        voices = asyncio.run(_fetch_voices_async())
        if voices:
            _write_cached_voices(voices)
            logger.info(f"Loaded {len(voices)} Edge-TTS voices from network")
            return voices
    except Exception as exc:
        logger.warning(f"Edge-TTS voice fetch failed, using fallback list: {exc}")
    return []


# Pre-populate the in-memory list. We deliberately mutate this list
# (instead of rebinding) so existing imports of the symbol see updates.
EDGE_TTS_VOICES: List[Dict[str, Any]] = []


def _initial_load() -> None:
    cached = _read_cached_voices()
    if cached:
        EDGE_TTS_VOICES.extend(_augment_voice(v) for v in cached)
        logger.debug(f"Loaded {len(cached)} Edge-TTS voices from cache")
        return
    fresh = _refresh_voices_blocking()
    if fresh:
        EDGE_TTS_VOICES.extend(fresh)
        return
    EDGE_TTS_VOICES.extend(_augment_voice(v) for v in _FALLBACK_VOICES)


# Run once at import time. Failures are harmless because we always have
# the fallback list.
with contextlib.suppress(Exception):
    _initial_load()


def get_edge_tts_voices(locale: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return the current voice catalog, optionally filtered by locale."""
    if not EDGE_TTS_VOICES:
        with contextlib.suppress(Exception):
            _initial_load()
    if locale:
        return [v for v in EDGE_TTS_VOICES if v.get("locale") == locale]
    return list(EDGE_TTS_VOICES)


def get_voice_display_name(
    voice_id: str, tr_func=None, locale: str = "zh_CN"
) -> str:
    """
    Build a friendly display name for the voice dropdown.

    Format: ``[Locale Display] short-name (gender)`` for non-zh UIs;
    falls back to the legacy translation key when the UI is in Chinese
    and a translation function is provided.
    """
    voice_config = next((v for v in EDGE_TTS_VOICES if v["id"] == voice_id), None)
    if not voice_config:
        return voice_id

    if locale == "zh_CN" and tr_func:
        translated = tr_func(voice_config.get("label_key", ""))
        # tr() returns the key itself when missing; treat that as "no
        # translation" and fall through to the auto-formatted name.
        if translated and not translated.startswith("tts.voice."):
            return translated

    locale_label = voice_config.get("locale_label") or _LOCALE_NAMES.get(
        voice_config.get("locale", ""), voice_config.get("locale", "")
    )
    gender = voice_config.get("gender") or ""
    suffix = f" ({gender})" if gender else ""
    return f"[{locale_label}] {voice_id}{suffix}"


def speed_to_rate(speed: float) -> str:
    """Convert speed multiplier to Edge-TTS ``rate`` parameter string."""
    percentage = int((speed - 1.0) * 100)
    sign = "+" if percentage >= 0 else ""
    return f"{sign}{percentage}%"
