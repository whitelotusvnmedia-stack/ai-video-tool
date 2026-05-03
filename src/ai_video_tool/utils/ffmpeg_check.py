"""Lightweight ffmpeg/ffprobe availability checks."""
from __future__ import annotations

import shutil
import subprocess
from functools import lru_cache


class FFmpegNotFoundError(RuntimeError):
    """Raised when ffmpeg or ffprobe isn't on PATH."""


@lru_cache(maxsize=1)
def ffmpeg_path() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise FFmpegNotFoundError(
            "ffmpeg is not on PATH. Install it: "
            "Linux `sudo apt install ffmpeg`, macOS `brew install ffmpeg`, "
            "Windows https://www.gyan.dev/ffmpeg/builds/"
        )
    return path


@lru_cache(maxsize=1)
def ffprobe_path() -> str:
    path = shutil.which("ffprobe")
    if not path:
        raise FFmpegNotFoundError("ffprobe is not on PATH (usually shipped with ffmpeg)")
    return path


def ffprobe_duration(media_path: str) -> float:
    """Return the duration (seconds) of an audio/video file using ffprobe."""
    cmd = [
        ffprobe_path(),
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(media_path),
    ]
    out = subprocess.check_output(cmd, text=True).strip()
    try:
        return float(out)
    except ValueError as exc:
        raise RuntimeError(f"ffprobe returned non-numeric duration: {out!r}") from exc
