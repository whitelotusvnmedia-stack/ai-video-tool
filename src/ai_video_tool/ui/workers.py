"""QThread wrappers that run the pipeline off the UI thread."""
from __future__ import annotations

import traceback

from PyQt6.QtCore import QObject, QThread, pyqtSignal

from ai_video_tool.agents.script_agent import ScriptAgent, ScriptOptions
from ai_video_tool.config import AppConfig
from ai_video_tool.models import Scene
from ai_video_tool.pipeline import VideoPipeline
from ai_video_tool.ui.project_sidebar import write_project_status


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
    """Runs the full VideoPipeline.build() and emits stage / progress / log signals."""

    progress = pyqtSignal(str, float)              # (message, fraction in [0,1])
    stage = pyqtSignal(str, str)                    # (stage_id, status)
    log = pyqtSignal(str, str)                      # (level, message)
    scenes_ready = pyqtSignal(list)                 # initial list[Scene] after B2
    scene_updated = pyqtSignal(int)                 # scene index (1-based)
    finished = pyqtSignal(object)                   # Project
    failed = pyqtSignal(str)

    def __init__(
        self,
        text: str,
        title: str,
        config: AppConfig,
        script_options: ScriptOptions | None = None,
        mode: str = "fast",
    ) -> None:
        super().__init__()
        self.text = text
        self.title = title
        self.config = config
        self.script_options = script_options
        self.mode = mode
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    # ------------------------------------------------------------------
    def run(self) -> None:
        ws = self.config.output_dir / VideoPipeline._slugify(self.title)
        write_project_status(ws, "running", f"mode={self.mode}")
        try:
            # Inject log_fn into Gemini client so retries/key-rotation surface in UI.
            pipeline = VideoPipeline(self.config, self.script_options)
            if pipeline._gemini is not None:
                pipeline._gemini.log_fn = lambda lvl, msg: self.log.emit(lvl, msg)

            self.log.emit("info", f"Bắt đầu pipeline (mode={self.mode}) — {self.title}")

            def on_progress(msg: str, frac: float) -> None:
                if self._cancelled:
                    raise RuntimeError("Cancelled")
                self.progress.emit(msg, frac)

            def on_stage(stage_id: str, status: str) -> None:
                self.stage.emit(stage_id, status)
                self.log.emit("ok" if status == "ok" else "info",
                              f"[{stage_id}] {status}")

            # Hook scene_updated: monkey-patch agents to emit per scene
            orig_tts = pipeline.tts_agent.synthesize_scene
            def tts_hook(scene, out_dir):  # noqa: ANN001
                r = orig_tts(scene, out_dir)
                self.scene_updated.emit(scene.index)
                return r
            pipeline.tts_agent.synthesize_scene = tts_hook  # type: ignore[assignment]

            orig_asset = pipeline.asset_agent.fetch_for_scene
            def asset_hook(scene, out_dir):  # noqa: ANN001
                r = orig_asset(scene, out_dir)
                self.scene_updated.emit(scene.index)
                return r
            pipeline.asset_agent.fetch_for_scene = asset_hook  # type: ignore[assignment]

            orig_html = pipeline.html_agent.generate_for_scene
            def html_hook(scene, out_dir):  # noqa: ANN001
                self.log.emit("info", f"[B5] Sinh HTML cảnh {scene.index}…")
                r = orig_html(scene, out_dir)
                self.scene_updated.emit(scene.index)
                return r
            pipeline.html_agent.generate_for_scene = html_hook  # type: ignore[assignment]

            project = pipeline.build(
                text=self.text,
                title=self.title,
                on_progress=on_progress,
                on_stage=on_stage,
                mode=self.mode,
            )
            self.scenes_ready.emit(project.scenes)
            for s in project.scenes:
                self.scene_updated.emit(s.index)
            self.log.emit("ok", f"Hoàn tất → {project.final_video}")
            write_project_status(
                project.workspace,
                "ok",
                f"{len(project.scenes)} cảnh • {self.mode}",
            )
            self.finished.emit(project)

        except Exception:  # noqa: BLE001
            tb = traceback.format_exc()
            last = tb.splitlines()[-1] if tb.splitlines() else "Unknown error"
            self.log.emit("error", last)
            write_project_status(ws, "failed", last[:140])
            self.failed.emit(tb)


def run_in_thread(worker: QObject) -> QThread:
    """Move ``worker`` onto a fresh QThread, start it, return the thread."""
    thread = QThread()
    worker.moveToThread(thread)
    thread.started.connect(worker.run)  # type: ignore[arg-type]
    return thread


SceneT = Scene  # noqa: F401
