"""High-level orchestrator with Fast and Design modes.

Stages mirror the reference tool:
  B2 — Kịch bản  (Script / Topic expansion)
  B3 — Asset     (Fast mode: Pexels images; skipped in Design mode)
  B4 — TTS + SRT (audio + word-level timings)
  B5 — HTML Scene (Design mode only)
  B6 — Render    (per-scene MP4)
  B7 — Ghép & Mix (concat + optional XFade/BGM/Logo)
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from ai_video_tool.agents import (
    AssetAgent,
    GeminiClient,
    GeminiConfig,
    HTMLSceneAgent,
    ScriptAgent,
    SubtitleAgent,
    TopicAgent,
    TTSAgent,
)
from ai_video_tool.agents.script_agent import ScriptOptions
from ai_video_tool.agents.topic_agent import TopicOptions
from ai_video_tool.config import AppConfig, get_config
from ai_video_tool.models import Project
from ai_video_tool.render import FFmpegEngine
from ai_video_tool.utils.logger import get_logger

log = get_logger(__name__)

ProgressFn = Callable[[str, float], None]
StageFn = Callable[[str, str], None]  # (stage_id, status)  e.g. ("B5", "running")


class VideoPipeline:
    def __init__(
        self,
        config: AppConfig | None = None,
        script_options: ScriptOptions | None = None,
        topic_options: TopicOptions | None = None,
    ) -> None:
        self.config = config or get_config()
        self.script_agent = ScriptAgent(script_options)
        self.asset_agent = AssetAgent(self.config)
        self.tts_agent = TTSAgent(self.config)
        self.subtitle_agent = SubtitleAgent(self.config)
        self.engine = FFmpegEngine(self.config)
        self._gemini = self._init_gemini()
        self.topic_agent = TopicAgent(self._gemini, topic_options)
        self.html_agent = HTMLSceneAgent(self.config, self._gemini)

    # -------------------------------------------------------------------
    def _init_gemini(self) -> GeminiClient | None:
        # Pull multi-key list from persisted UserSettings if available
        keys: list[str] = []
        try:
            from ai_video_tool.settings import UserSettings
            us = UserSettings.load()
            keys = list(us.gemini_keys)
        except Exception:  # noqa: BLE001
            pass
        if self.config.gemini_api_key and self.config.gemini_api_key not in keys:
            keys.insert(0, self.config.gemini_api_key)
        if not keys:
            return None
        try:
            return GeminiClient(
                GeminiConfig(
                    api_keys=keys,
                    model=self.config.gemini_model,
                )
            )
        except Exception as exc:  # noqa: BLE001
            log.warning("Failed to init Gemini client (%s); AI features disabled", exc)
            return None

    # -------------------------------------------------------------------
    def build(
        self,
        text: str,
        title: str,
        workspace: Path | None = None,
        on_progress: ProgressFn | None = None,
        on_stage: StageFn | None = None,
        mode: str | None = None,
    ) -> Project:
        ws = workspace or (self.config.output_dir / self._slugify(title))
        project = Project(title=title, workspace=ws)
        project.ensure_dirs()

        render_mode = (mode or self.config.render_mode or "fast").lower()
        if render_mode not in ("fast", "design"):
            render_mode = "fast"

        def report(msg: str, frac: float) -> None:
            log.info("[%4.0f%%] %s", frac * 100, msg)
            if on_progress:
                on_progress(msg, frac)

        def stage(stage_id: str, status: str) -> None:
            log.info("STAGE %s -> %s", stage_id, status)
            if on_stage:
                on_stage(stage_id, status)

        # ---- B2: Script ----------------------------------------------------
        stage("B2", "running")
        report("Đang tách kịch bản…", 0.02)
        if render_mode == "design":
            project.scenes = self.topic_agent.expand(text)
        else:
            project.scenes = self.script_agent.split(text)
        if not project.scenes:
            stage("B2", "failed")
            raise ValueError("Script produced no scenes — is the input empty?")
        stage("B2", "ok")

        n = len(project.scenes)

        # ---- B3: Asset (Fast mode only) -----------------------------------
        if render_mode == "fast":
            stage("B3", "running")
            for i, scene in enumerate(project.scenes, start=1):
                report(f"Tải hình ảnh {i}/{n}", 0.05 + 0.20 * (i / n))
                self.asset_agent.fetch_for_scene(scene, project.image_dir)
            stage("B3", "ok")

        # ---- B4: TTS + SRT ------------------------------------------------
        stage("B4", "running")
        for i, scene in enumerate(project.scenes, start=1):
            report(f"Sinh giọng đọc {i}/{n}", 0.30 + 0.20 * (i / n))
            self.tts_agent.synthesize_scene(scene, project.audio_dir)
        report("Căn chỉnh phụ đề (word timings)", 0.52)
        self.subtitle_agent.annotate_all(project.scenes)
        stage("B4", "ok")

        # ---- B5: HTML Scene (Design mode only) ----------------------------
        if render_mode == "design":
            stage("B5", "running")
            for i, scene in enumerate(project.scenes, start=1):
                report(f"Sinh HTML cảnh {i}/{n}", 0.55 + 0.10 * (i / n))
                self.html_agent.generate_for_scene(scene, project.html_dir)
            stage("B5", "ok")

        # ---- B6: Render per-scene ------------------------------------------
        stage("B6", "running")
        out_path = project.workspace / f"{self._slugify(title)}.mp4"

        def render_progress(msg: str, frac: float) -> None:
            report(msg, 0.65 + 0.30 * frac)

        if render_mode == "design":
            from ai_video_tool.render.playwright_engine import PlaywrightHTMLRenderer

            renderer = PlaywrightHTMLRenderer(self.config)
            for i, scene in enumerate(project.scenes, start=1):
                report(f"Render cảnh {i}/{n}", 0.65 + 0.20 * (i / n))
                renderer.render_scene(scene, project)
                scene.video_ok = True
            # Use the FFmpeg concat path on the rendered per-scene clips
            self.engine.concat_only(project, out_path)
        else:
            self.engine.render_project(project, out_path, on_progress=render_progress)
            for s in project.scenes:
                s.video_ok = True

        stage("B6", "ok")

        # ---- B7: Mix (BGM/Logo) -------------------------------------------
        stage("B7", "running")
        if self.config.bgm_path or self.config.logo_path:
            mixed = project.workspace / f"{self._slugify(title)}_mixed.mp4"
            self.engine.apply_bgm_and_logo(out_path, mixed, self.config)
            project.final_video = mixed
        else:
            project.final_video = out_path
        stage("B7", "ok")
        report("Hoàn tất", 1.0)

        return project

    # -------------------------------------------------------------------
    @staticmethod
    def _slugify(s: str) -> str:
        import re
        slug = re.sub(r"[^\w\-]+", "_", s.strip().lower(), flags=re.UNICODE)
        slug = re.sub(r"_+", "_", slug).strip("_")
        return slug or "project"
