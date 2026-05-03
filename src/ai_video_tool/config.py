"""Application configuration — env vars + .env file + sensible defaults."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover - python-dotenv is a hard dep but be defensive
    pass


def _env(key: str, default: str = "") -> str:
    return os.environ.get(key, default).strip()


def _env_bool(key: str, default: bool = False) -> bool:
    raw = _env(key, "").lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on"}


@dataclass
class AppConfig:
    """Runtime configuration. Override fields directly or via env vars."""

    # API keys (all optional)
    pexels_api_key: str = field(default_factory=lambda: _env("PEXELS_API_KEY"))
    elevenlabs_api_key: str = field(default_factory=lambda: _env("ELEVENLABS_API_KEY"))
    elevenlabs_voice_id: str = field(
        default_factory=lambda: _env("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")
    )
    gemini_api_key: str = field(default_factory=lambda: _env("GEMINI_API_KEY"))
    gemini_model: str = field(
        default_factory=lambda: _env("GEMINI_MODEL", "gemini-flash-latest")
    )

    # Render mode: "fast" (Pexels + zoompan) or "design" (Gemini HTML + Playwright)
    render_mode: str = field(default_factory=lambda: _env("RENDER_MODE", "fast"))

    # Provider selection
    tts_provider: str = field(default_factory=lambda: _env("TTS_PROVIDER", "gtts"))
    tts_lang: str = field(default_factory=lambda: _env("TTS_LANG", "vi"))
    image_provider: str = field(default_factory=lambda: _env("IMAGE_PROVIDER", "pexels"))
    local_image_dir: str = field(default_factory=lambda: _env("LOCAL_IMAGE_DIR"))

    # BGM (optional background music for Design mode mix)
    bgm_path: str = field(default_factory=lambda: _env("BGM_PATH"))
    logo_path: str = field(default_factory=lambda: _env("LOGO_PATH"))
    xfade_duration: float = 0.5  # seconds of crossfade between clips

    # Whisper (word-level subtitles)
    whisper_model: str = field(default_factory=lambda: _env("WHISPER_MODEL", "base"))

    # I/O
    output_dir: Path = field(
        default_factory=lambda: Path(_env("OUTPUT_DIR", "output")).expanduser().resolve()
    )

    # Video
    video_width: int = 1080
    video_height: int = 1920  # 9:16 vertical
    video_fps: int = 30
    background_music_volume: float = 0.08

    # Subtitle defaults
    subtitle_font: str = "DejaVu Sans"
    subtitle_font_size: int = 64
    subtitle_primary_color: str = "&H00FFFFFF"  # white (ASS BGR + alpha)
    subtitle_highlight_color: str = "&H0000F0FF"  # yellow highlight
    subtitle_outline_color: str = "&H00000000"

    def ensure_dirs(self) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def has_pexels(self) -> bool:
        return bool(self.pexels_api_key)

    def has_elevenlabs(self) -> bool:
        return bool(self.elevenlabs_api_key)

    def has_gemini(self) -> bool:
        return bool(self.gemini_api_key)


_GLOBAL_CONFIG: AppConfig | None = None


def get_config() -> AppConfig:
    """Return a process-wide singleton config (re-read env on first access)."""
    global _GLOBAL_CONFIG
    if _GLOBAL_CONFIG is None:
        _GLOBAL_CONFIG = AppConfig()
        _GLOBAL_CONFIG.ensure_dirs()
    return _GLOBAL_CONFIG


def reset_config() -> None:
    """Clear the cached config (useful in tests / after env edits)."""
    global _GLOBAL_CONFIG
    _GLOBAL_CONFIG = None
