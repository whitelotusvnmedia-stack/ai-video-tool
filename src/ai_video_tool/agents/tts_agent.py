"""TTS Agent — synthesises an MP3 per scene with selectable provider."""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Protocol

from ai_video_tool.config import AppConfig
from ai_video_tool.models import Scene
from ai_video_tool.utils.ffmpeg_check import ffprobe_duration
from ai_video_tool.utils.logger import get_logger

log = get_logger(__name__)


class TTSProvider(Protocol):
    """Synth a single text to an audio file (MP3)."""

    name: str

    def synthesize(self, text: str, out_path: Path, lang: str) -> None: ...


# ---------------------------------------------------------------------------
# Providers
# ---------------------------------------------------------------------------
class GTTSProvider:
    name = "gtts"

    def synthesize(self, text: str, out_path: Path, lang: str) -> None:
        from gtts import gTTS  # lazy import

        tts = gTTS(text=text, lang=lang, slow=False)
        tts.save(str(out_path))


class EdgeTTSProvider:
    """Microsoft Edge online TTS (free, high quality, supports many languages)."""

    name = "edge"

    # Decent default voices per language; users may override via env.
    DEFAULT_VOICES = {
        "vi": "vi-VN-NamMinhNeural",
        "en": "en-US-AriaNeural",
        "en-us": "en-US-AriaNeural",
        "ja": "ja-JP-NanamiNeural",
        "ko": "ko-KR-SunHiNeural",
        "zh": "zh-CN-XiaoxiaoNeural",
    }

    def __init__(self, voice: str | None = None) -> None:
        self.voice = voice

    def synthesize(self, text: str, out_path: Path, lang: str) -> None:
        import edge_tts  # lazy import

        voice = self.voice or self.DEFAULT_VOICES.get(lang.lower(), "en-US-AriaNeural")

        async def _run() -> None:
            communicate = edge_tts.Communicate(text=text, voice=voice)
            await communicate.save(str(out_path))

        try:
            asyncio.run(_run())
        except RuntimeError:
            # Already in a running loop (e.g. inside Qt event loop with qasync) — fall back.
            loop = asyncio.new_event_loop()
            try:
                loop.run_until_complete(_run())
            finally:
                loop.close()


class ElevenLabsProvider:
    name = "elevenlabs"

    def __init__(self, api_key: str, voice_id: str) -> None:
        if not api_key:
            raise ValueError("ELEVENLABS_API_KEY is required for elevenlabs provider")
        self.api_key = api_key
        self.voice_id = voice_id

    def synthesize(self, text: str, out_path: Path, lang: str) -> None:
        import requests  # lazy import

        url = f"https://api.elevenlabs.io/v1/text-to-speech/{self.voice_id}"
        headers = {
            "xi-api-key": self.api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        }
        payload = {
            "text": text,
            "model_id": "eleven_multilingual_v2",
            "voice_settings": {"stability": 0.4, "similarity_boost": 0.85},
        }
        resp = requests.post(url, json=payload, headers=headers, timeout=60)
        resp.raise_for_status()
        out_path.write_bytes(resp.content)


# ---------------------------------------------------------------------------
# Agent facade
# ---------------------------------------------------------------------------
class TTSAgent:
    def __init__(self, config: AppConfig, provider: TTSProvider | None = None) -> None:
        self.config = config
        self.provider = provider or self._build_provider(config)
        log.info("TTSAgent provider=%s lang=%s", self.provider.name, config.tts_lang)

    @staticmethod
    def _build_provider(config: AppConfig) -> TTSProvider:
        choice = (config.tts_provider or "gtts").lower()
        if choice == "elevenlabs":
            if not config.has_elevenlabs():
                log.warning("ELEVENLABS_API_KEY not set, falling back to gTTS")
                return GTTSProvider()
            return ElevenLabsProvider(config.elevenlabs_api_key, config.elevenlabs_voice_id)
        if choice == "edge":
            return EdgeTTSProvider()
        return GTTSProvider()

    def synthesize_scene(self, scene: Scene, out_dir: Path) -> Path:
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f"scene_{scene.index:03d}.mp3"
        log.info("TTS scene %d via %s -> %s", scene.index, self.provider.name, out_path.name)
        self.provider.synthesize(scene.text, out_path, self.config.tts_lang)
        scene.audio_path = out_path
        scene.duration = ffprobe_duration(str(out_path))
        scene.audio_ok = True
        return out_path

    def synthesize_all(self, scenes: list[Scene], out_dir: Path) -> list[Path]:
        return [self.synthesize_scene(s, out_dir) for s in scenes]
