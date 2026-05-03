"""User settings persisted to ~/.ai_video_tool/settings.json.

Keeps Gemini multi-key list, preferred model, render mode, BGM/Logo paths, etc.
"""
from __future__ import annotations

import contextlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ai_video_tool.utils.logger import get_logger

log = get_logger(__name__)


SETTINGS_DIR = Path.home() / ".ai_video_tool"
SETTINGS_FILE = SETTINGS_DIR / "settings.json"


@dataclass
class UserSettings:
    """Persisted, UI-editable settings. NOT secret-safe — keys stored in plain JSON."""

    gemini_keys: list[str] = field(default_factory=list)
    gemini_model: str = "gemini-flash-latest"
    pexels_key: str = ""
    elevenlabs_key: str = ""
    elevenlabs_voice_id: str = "21m00Tcm4TlvDq8ikWAM"

    render_mode: str = "fast"  # "fast" or "design"
    tts_provider: str = "gtts"
    tts_lang: str = "vi"
    image_provider: str = "pexels"

    bgm_path: str = ""
    logo_path: str = ""
    background_music_volume: float = 0.08

    seconds_per_scene: int = 5
    target_total_seconds: int = 30

    @classmethod
    def load(cls, path: Path | None = None) -> UserSettings:
        p = path or SETTINGS_FILE
        if not p.exists():
            return cls()
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            log.warning("Failed to load settings %s (%s); using defaults", p, exc)
            return cls()
        # Filter unknown keys
        valid = {f for f in cls.__dataclass_fields__}
        clean = {k: v for k, v in data.items() if k in valid}
        try:
            return cls(**clean)
        except TypeError as exc:  # pragma: no cover
            log.warning("Invalid settings shape (%s); using defaults", exc)
            return cls()

    def save(self, path: Path | None = None) -> Path:
        p = path or SETTINGS_FILE
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        with contextlib.suppress(OSError):  # contains API keys
            p.chmod(0o600)
        return p

    # ------------------------------------------------------------------
    def merge_into_config(self, config) -> None:  # noqa: ANN001
        """Apply settings to an AppConfig in-place (only when values are set)."""
        if self.gemini_keys:
            config.gemini_api_key = self.gemini_keys[0]
        if self.gemini_model:
            config.gemini_model = self.gemini_model
        if self.pexels_key:
            config.pexels_api_key = self.pexels_key
        if self.elevenlabs_key:
            config.elevenlabs_api_key = self.elevenlabs_key
        if self.elevenlabs_voice_id:
            config.elevenlabs_voice_id = self.elevenlabs_voice_id
        if self.render_mode:
            config.render_mode = self.render_mode
        if self.tts_provider:
            config.tts_provider = self.tts_provider
        if self.tts_lang:
            config.tts_lang = self.tts_lang
        if self.image_provider:
            config.image_provider = self.image_provider
        if self.bgm_path:
            config.bgm_path = self.bgm_path
        if self.logo_path:
            config.logo_path = self.logo_path
        if self.background_music_volume is not None:
            config.background_music_volume = self.background_music_volume
