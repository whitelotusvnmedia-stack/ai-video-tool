"""QThread wrappers that run the pipeline off the UI thread."""
from __future__ import annotations

import traceback
from pathlib import Path

from PyQt6.QtCore import QObject, QThread, pyqtSignal

from ai_video_tool.agents.script_agent import ScriptAgent, ScriptOptions
from ai_video_tool.config import AppConfig
from ai_video_tool.models import Project, Scene
from ai_video_tool.pipeline import VideoPipeline


class ScriptSplitWorker(QObject):
    """Lightweight: split the text on a worker thread (still useful for long inputs)."""

    finished = pyqtSignal(list)  # list[Scene]
    failed = pyqtSignal(str)

    def __init__(self, text: str, options: ScriptOptions | None = None) -> None:
        super().__init__()
        self.text = text
        self.options = options

    def run(self) -> None:
        try:
            agent = ScriptAgent(self.options)
            scenes = agent.split(self.text)
            self.finished.emit(scenes)
        except Exception:  # noqa: BLE001
            self.failed.emit(traceback.format_exc())


class PipelineWorker(QObject):
    """Runs the full pipeline (assets + TTS + subs + render) and emits progress."""

    progress = pyqtSignal(str, float)  # message, fraction
    scene_updated = pyqtSignal(int)  # scene index (1-based)
    finished = pyqtSignal(object)  # Project
    failed = pyqtSignal(str)

    def __init__(
        self,
        text: str,
        title: str,
        config: AppConfig,
        script_options: ScriptOptions | None = None,
    ) -> None:
        super().__init__()
        self.text = text
        self.title = title
        self.config = config
        self.script_options = script_options
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    # ------------------------------------------------------------------
    def run(self) -> None:
        try:
            pipeline = VideoPipeline(self.config, self.script_options)

            def on_progress(msg: str, frac: float) -> None:
                self.progress.emit(msg, frac)

            # Re-implement build() inline so we can emit scene_updated signals
            # whenever a scene's image / audio is freshly produced.
            project = Project(
                title=self.title,
                workspace=self.config.output_dir / pipeline._slugify(self.title),
            )
            project.ensure_dirs()

            on_progress("Splitting script", 0.02)
            project.scenes = pipeline.script_agent.split(self.text)
            if not project.scenes:
                raise ValueError("Script produced no scenes")

            n = len(project.scenes)
            for i, scene in enumerate(project.scenes, start=1):
                if self._cancelled:
                    raise RuntimeError("Cancelled")
                on_progress(f"Fetching image {i}/{n}", 0.05 + 0.20 * (i / n))
                pipeline.asset_agent.fetch_for_scene(scene, project.image_dir)
                self.scene_updated.emit(i)

            for i, scene in enumerate(project.scenes, start=1):
                if self._cancelled:
                    raise RuntimeError("Cancelled")
                on_progress(f"Synthesizing voice {i}/{n}", 0.30 + 0.25 * (i / n))
                pipeline.tts_agent.synthesize_scene(scene, project.audio_dir)
                self.scene_updated.emit(i)

            on_progress("Aligning subtitles", 0.58)
            pipeline.subtitle_agent.annotate_all(project.scenes)
            for s in project.scenes:
                self.scene_updated.emit(s.index)

            out_path: Path = project.workspace / f"{pipeline._slugify(self.title)}.mp4"

            def render_progress(msg: str, frac: float) -> None:
                if self._cancelled:
                    raise RuntimeError("Cancelled")
                on_progress(msg, 0.60 + 0.40 * frac)

            pipeline.engine.render_project(project, out_path, on_progress=render_progress)
            project.final_video = out_path
            self.finished.emit(project)
        except Exception:  # noqa: BLE001
            self.failed.emit(traceback.format_exc())


def run_in_thread(worker: QObject) -> QThread:
    """Move ``worker`` onto a fresh QThread, start it, return the thread."""
    thread = QThread()
    worker.moveToThread(thread)
    thread.started.connect(worker.run)  # type: ignore[arg-type]
    # Caller is responsible for connecting finished/failed signals to thread.quit
    return thread


# Convenience scene type alias for type-hint comments
SceneT = Scene  # noqa: F401
