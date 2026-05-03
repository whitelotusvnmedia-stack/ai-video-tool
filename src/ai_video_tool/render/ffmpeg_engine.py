"""FFmpeg-based render engine.

For each Scene we produce a per-scene MP4 (image + audio + zoompan + ASS
subtitles), then concatenate them with the concat demuxer.
"""
from __future__ import annotations

import shlex
import subprocess
from collections.abc import Callable
from pathlib import Path

from ai_video_tool.config import AppConfig
from ai_video_tool.models import Project, Scene
from ai_video_tool.render.ass_subtitles import write_ass
from ai_video_tool.utils.ffmpeg_check import ffmpeg_path
from ai_video_tool.utils.logger import get_logger

log = get_logger(__name__)


ProgressFn = Callable[[str, float], None]
"""Progress callback: (message, fraction in [0,1]) -> None."""


class FFmpegEngine:
    """Pure-Python wrapper around the ffmpeg CLI."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config

    # -------------------------------------------------------------------
    # Per-scene render
    # -------------------------------------------------------------------
    def render_scene(self, scene: Scene, project: Project) -> Path:
        if not scene.image_path or not scene.audio_path:
            raise ValueError(f"Scene {scene.index} missing image/audio")
        if scene.duration <= 0:
            raise ValueError(f"Scene {scene.index} has zero duration")

        out = project.clip_dir / f"scene_{scene.index:03d}.mp4"

        ass_path = project.subtitle_dir / f"scene_{scene.index:03d}.ass"
        write_ass(scene, self.config, ass_path)

        w, h, fps = self.config.video_width, self.config.video_height, self.config.video_fps
        duration = scene.duration
        # zoompan needs total frame count (d). Add 1 frame margin.
        total_frames = max(int(duration * fps) + 1, 2)

        # Smooth Ken Burns: gentle zoom in to 1.10x over the scene.
        # Use scale=8000:-1 first to avoid the well-known zoompan jitter at low res.
        zoompan = (
            f"scale=8000:-1,"
            f"zoompan=z='min(zoom+0.0005,1.10)':d={total_frames}:"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"s={w}x{h}:fps={fps},"
            f"setsar=1"
        )
        # Subtitles filter: escape the path for ffmpeg's filtergraph parser.
        sub_path_escaped = self._escape_ffmpeg_path(ass_path)
        vf = f"{zoompan},subtitles='{sub_path_escaped}'"

        cmd = [
            ffmpeg_path(),
            "-y",
            "-loop", "1",
            "-framerate", str(fps),
            "-i", str(scene.image_path),
            "-i", str(scene.audio_path),
            "-vf", vf,
            "-t", f"{duration:.3f}",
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
        log.debug("ffmpeg scene %d: %s", scene.index, shlex.join(cmd))
        self._run(cmd)
        scene.video_path = out
        return out

    # -------------------------------------------------------------------
    # Concatenation
    # -------------------------------------------------------------------
    def concat_scenes(self, project: Project, output_path: Path) -> Path:
        clips = [s.video_path for s in project.scenes if s.video_path]
        if not clips:
            raise RuntimeError("No rendered scene clips to concatenate")

        list_file = project.workspace / "concat.txt"
        list_file.write_text(
            "\n".join(f"file '{Path(c).resolve()}'" for c in clips) + "\n",
            encoding="utf-8",
        )
        cmd = [
            ffmpeg_path(),
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(list_file),
            "-c", "copy",
            "-movflags", "+faststart",
            str(output_path),
        ]
        log.debug("ffmpeg concat: %s", shlex.join(cmd))
        try:
            self._run(cmd)
        except subprocess.CalledProcessError as exc:
            log.warning("Stream-copy concat failed (%s); re-encoding", exc)
            # If clips have mismatched params, fall back to a re-encode concat.
            cmd_reencode = [
                ffmpeg_path(),
                "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", str(list_file),
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "20",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                "-b:a", "192k",
                "-movflags", "+faststart",
                str(output_path),
            ]
            self._run(cmd_reencode)

        project.final_video = output_path
        return output_path

    # -------------------------------------------------------------------
    # Convenience: render everything
    # -------------------------------------------------------------------
    def render_project(
        self,
        project: Project,
        output_path: Path,
        on_progress: ProgressFn | None = None,
    ) -> Path:
        n = len(project.scenes)
        if n == 0:
            raise RuntimeError("Project has no scenes")
        for i, scene in enumerate(project.scenes, start=1):
            if on_progress:
                on_progress(f"Render scene {i}/{n}", (i - 1) / (n + 1))
            self.render_scene(scene, project)
        if on_progress:
            on_progress("Concat scenes", n / (n + 1))
        out = self.concat_scenes(project, output_path)
        if on_progress:
            on_progress("Done", 1.0)
        return out

    # -------------------------------------------------------------------
    @staticmethod
    def _run(cmd: list[str]) -> None:
        try:
            subprocess.run(cmd, check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError as exc:
            stderr = exc.stderr or ""
            stdout = exc.stdout or ""
            tail = "\n".join((stdout + "\n" + stderr).splitlines()[-30:])
            raise RuntimeError(f"ffmpeg failed:\n{tail}") from exc

    @staticmethod
    def _escape_ffmpeg_path(p: Path) -> str:
        """Escape a path for use inside an ffmpeg filtergraph string."""
        s = str(p.resolve())
        # Backslashes and special chars must be escaped for the filtergraph parser.
        return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")

    # -------------------------------------------------------------------
    # Concat-only — used by Design mode (per-scene clips are pre-rendered)
    # -------------------------------------------------------------------
    def concat_only(self, project: Project, output_path: Path) -> Path:
        return self.concat_scenes(project, output_path)

    # -------------------------------------------------------------------
    # Optional: BGM + Logo overlay (B7 — Mix)
    # -------------------------------------------------------------------
    def apply_bgm_and_logo(
        self,
        in_video: Path,
        out_video: Path,
        config: AppConfig,
    ) -> Path:
        """Mix optional background music + overlay an optional logo.

        - BGM: looped + volume-reduced + ducked under voice via amix.
        - Logo: top-right corner, ~12% width, 80% opacity.
        """
        cmd: list[str] = [ffmpeg_path(), "-y", "-i", str(in_video)]
        filter_parts: list[str] = []
        last_v = "0:v"
        last_a = "0:a"

        if config.bgm_path and Path(config.bgm_path).exists():
            cmd += ["-stream_loop", "-1", "-i", str(config.bgm_path)]
            bgm_idx = len([a for a in cmd if a == "-i"]) - 1
            vol = max(0.05, min(1.0, config.background_music_volume))
            filter_parts.append(
                f"[{bgm_idx}:a]volume={vol},aloop=loop=-1:size=2e9[bgm];"
                f"[{last_a}][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]"
            )
            last_a = "aout"

        if config.logo_path and Path(config.logo_path).exists():
            cmd += ["-i", str(config.logo_path)]
            logo_idx = len([a for a in cmd if a == "-i"]) - 1
            # Scale logo to ~12% of video width, position top-right with 40px margin
            target_w = int(config.video_width * 0.12)
            filter_parts.append(
                f"[{logo_idx}:v]scale={target_w}:-1,format=rgba,"
                f"colorchannelmixer=aa=0.85[lg];"
                f"[{last_v}][lg]overlay=W-w-40:40[vout]"
            )
            last_v = "vout"

        if filter_parts:
            cmd += ["-filter_complex", ";".join(filter_parts)]
            cmd += ["-map", f"[{last_v}]" if last_v.startswith("v") else "0:v"]
            cmd += ["-map", f"[{last_a}]" if last_a.startswith("a") else "0:a"]
        else:
            cmd += ["-c", "copy"]

        if filter_parts:
            cmd += [
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k",
                "-shortest",
            ]
        cmd += ["-movflags", "+faststart", str(out_video)]
        log.debug("ffmpeg mix: %s", shlex.join(cmd))
        self._run(cmd)
        return out_video
