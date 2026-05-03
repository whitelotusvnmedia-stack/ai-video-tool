"""High-level orchestrator: text → scenes → assets → audio → subtitles → render."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from ai_video_tool.agents import AssetAgent, ScriptAgent, SubtitleAgent, TTSAgent
from ai_video_tool.agents.script_agent import ScriptOptions
from ai_video_tool.config import AppConfig, get_config
from ai_video_tool.models import Project
from ai_video_tool.render import FFmpegEngine
from ai_video_tool.utils.logger import get_logger

log = get_logger(__name__)

ProgressFn = Callable[[str, float], None]


class VideoPipeline:
    def __init__(
        self,
        config: AppConfig | None = None,
        script_options: ScriptOptions | None = None,
    ) -> None:
        self.config = config or get_config()
        self.script_agent = ScriptAgent(script_options)
        self.asset_agent = AssetAgent(self.config)
        self.tts_agent = TTSAgent(self.config)
        self.subtitle_agent = SubtitleAgent(self.config)
        self.engine = FFmpegEngine(self.config)

    # -------------------------------------------------------------------
    def build(
        self,
        text: str,
        title: str,
        workspace: Path | None = None,
        on_progress: ProgressFn | None = None,
    ) -> Project:
        ws = workspace or (self.config.output_dir / self._slugify(title))
        project = Project(title=title, workspace=ws)
        project.ensure_dirs()

        def report(msg: str, frac: float) -> None:
            log.info("[%4.0f%%] %s", frac * 100, msg)
            if on_progress:
                on_progress(msg, frac)

        report("Splitting script", 0.02)
        project.scenes = self.script_agent.split(text)
        if not project.scenes:
            raise ValueError("Script produced no scenes — is the input empty?")

        n = len(project.scenes)
        for i, scene in enumerate(project.scenes, start=1):
            report(f"Fetching image {i}/{n}", 0.05 + 0.20 * (i / n))
            self.asset_agent.fetch_for_scene(scene, project.image_dir)

        for i, scene in enumerate(project.scenes, start=1):
            report(f"Synthesizing voice {i}/{n}", 0.30 + 0.25 * (i / n))
            self.tts_agent.synthesize_scene(scene, project.audio_dir)

        report("Aligning subtitles (word timings)", 0.58)
        self.subtitle_agent.annotate_all(project.scenes)

        out_path = project.workspace / f"{self._slugify(title)}.mp4"

        def render_progress(msg: str, frac: float) -> None:
            # Render takes the last 40% of the bar.
            report(msg, 0.60 + 0.40 * frac)

        self.engine.render_project(project, out_path, on_progress=render_progress)
        return project

    # -------------------------------------------------------------------
    @staticmethod
    def _slugify(s: str) -> str:
        import re
        slug = re.sub(r"[^\w\-]+", "_", s.strip().lower(), flags=re.UNICODE)
        slug = re.sub(r"_+", "_", slug).strip("_")
        return slug or "project"
