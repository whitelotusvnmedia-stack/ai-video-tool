"""Playwright-based HTML→MP4 renderer for the Design mode.

Each scene's HTML is loaded into a 1080x1920 viewport, video-recorded for the
scene's duration, then post-processed with ffmpeg into the per-scene MP4 (with
audio + subtitles) the existing FFmpegEngine knows how to concat.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from ai_video_tool.config import AppConfig
from ai_video_tool.models import Project, Scene
from ai_video_tool.render.ass_subtitles import write_ass
from ai_video_tool.render.ffmpeg_engine import FFmpegEngine
from ai_video_tool.utils.ffmpeg_check import ffmpeg_path
from ai_video_tool.utils.logger import get_logger

log = get_logger(__name__)


class PlaywrightRenderError(RuntimeError):
    """Raised when Playwright cannot capture an HTML scene."""


class PlaywrightHTMLRenderer:
    """Renders an HTML file (with optional CSS animations) to a vertical MP4."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        try:
            from playwright.sync_api import sync_playwright  # noqa: F401
        except ImportError as exc:  # pragma: no cover
            raise PlaywrightRenderError(
                "playwright is required for Design mode. "
                "Install with: pip install playwright && python -m playwright install chromium"
            ) from exc

    # ------------------------------------------------------------------
    def render_html_to_video(
        self,
        html_path: Path,
        out_video: Path,
        duration: float,
        viewport_w: int | None = None,
        viewport_h: int | None = None,
    ) -> Path:
        """Capture an HTML page for ``duration`` seconds → ``out_video`` (MP4)."""
        from playwright.sync_api import sync_playwright

        w = viewport_w or self.config.video_width
        h = viewport_h or self.config.video_height
        out_dir = out_video.parent
        out_dir.mkdir(parents=True, exist_ok=True)

        # Playwright records WebM into a directory; we then transcode to MP4.
        webm_dir = out_dir / "_pw_videos"
        if webm_dir.exists():
            shutil.rmtree(webm_dir)
        webm_dir.mkdir(parents=True, exist_ok=True)

        url = html_path.resolve().as_uri()

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                context = browser.new_context(
                    viewport={"width": w, "height": h},
                    record_video_dir=str(webm_dir),
                    record_video_size={"width": w, "height": h},
                    device_scale_factor=1,
                )
                page = context.new_page()
                page.goto(url, wait_until="networkidle", timeout=30000)
                # Capture for `duration` seconds
                page.wait_for_timeout(int(duration * 1000))
                page.close()
                context.close()
            finally:
                browser.close()

        # Find the produced WebM (Playwright names it deterministically inside webm_dir)
        webms = list(webm_dir.glob("*.webm"))
        if not webms:
            raise PlaywrightRenderError(f"No video produced in {webm_dir}")
        webm = webms[0]

        # Transcode WebM → MP4 (H.264/AAC) and trim to exact duration.
        cmd = [
            ffmpeg_path(),
            "-y",
            "-i", str(webm),
            "-t", f"{duration:.3f}",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-an",  # no audio (added later)
            "-movflags", "+faststart",
            str(out_video),
        ]
        try:
            subprocess.run(cmd, check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError as exc:
            tail = "\n".join(((exc.stderr or "") + (exc.stdout or "")).splitlines()[-20:])
            raise PlaywrightRenderError(f"ffmpeg transcode failed:\n{tail}") from exc
        finally:
            shutil.rmtree(webm_dir, ignore_errors=True)

        return out_video

    # ------------------------------------------------------------------
    def render_scene(self, scene: Scene, project: Project) -> Path:
        """Render one HTML scene to MP4 (video+audio+subtitles)."""
        if not scene.html_path:
            raise PlaywrightRenderError(f"Scene {scene.index} has no html_path")
        if not scene.audio_path:
            raise PlaywrightRenderError(f"Scene {scene.index} has no audio_path")
        if scene.duration <= 0:
            raise PlaywrightRenderError(f"Scene {scene.index} has zero duration")

        # Step 1: render HTML to a silent video clip
        silent = project.clip_dir / f"scene_{scene.index:03d}_silent.mp4"
        self.render_html_to_video(scene.html_path, silent, scene.duration)

        # Step 2: write ASS karaoke subtitles
        ass = project.subtitle_dir / f"scene_{scene.index:03d}.ass"
        write_ass(scene, self.config, ass)

        # Step 3: combine silent video + audio + subtitles
        out = project.clip_dir / f"scene_{scene.index:03d}.mp4"
        sub_path = FFmpegEngine._escape_ffmpeg_path(ass)
        cmd = [
            ffmpeg_path(),
            "-y",
            "-i", str(silent),
            "-i", str(scene.audio_path),
            "-vf", f"subtitles='{sub_path}'",
            "-t", f"{scene.duration:.3f}",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            "-movflags", "+faststart",
            str(out),
        ]
        try:
            subprocess.run(cmd, check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError as exc:
            tail = "\n".join(((exc.stderr or "") + (exc.stdout or "")).splitlines()[-20:])
            raise PlaywrightRenderError(f"ffmpeg mux failed:\n{tail}") from exc

        silent.unlink(missing_ok=True)
        scene.video_path = out
        return out
