"""Main application window — Hybrid (Fast + Design) layout."""
from __future__ import annotations

import contextlib
from pathlib import Path

from PyQt6.QtCore import Qt, QThread, QUrl
from PyQt6.QtGui import QAction, QDesktopServices
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
from PyQt6.QtMultimediaWidgets import QVideoWidget
from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from ai_video_tool.agents.script_agent import ScriptOptions
from ai_video_tool.config import AppConfig, get_config
from ai_video_tool.models import Project, Scene
from ai_video_tool.settings import UserSettings
from ai_video_tool.ui.ai_settings_dialog import AISettingsDialog
from ai_video_tool.ui.log_panel import LogPanel
from ai_video_tool.ui.project_sidebar import ProjectSidebar
from ai_video_tool.ui.scene_card import SceneCard
from ai_video_tool.ui.stage_strip import StageStrip
from ai_video_tool.ui.workers import PipelineWorker, ScriptSplitWorker, run_in_thread

SAMPLE_TEXT = (
    "Iran vừa gửi một tín hiệu hòa bình bất ngờ tới khu vực Trung Đông.\n"
    "Trọng tâm là điểm nóng eo biển Hormuz, nơi từng diễn ra nhiều cuộc đối đầu.\n"
    "Các nhà phân tích cho rằng động thái này có thể làm dịu giá dầu toàn cầu.\n"
    "Tuy nhiên, vẫn còn nhiều ẩn số xung quanh cam kết thực sự của Tehran.\n"
)


class MainWindow(QMainWindow):
    def __init__(self, config: AppConfig | None = None) -> None:
        super().__init__()
        self.config = config or get_config()
        self.settings = UserSettings.load()
        self.settings.merge_into_config(self.config)

        self.setWindowTitle("AI Video Tool — Faceless Shorts/TikTok Generator")
        self.resize(1600, 950)

        self.project: Project | None = None
        self.scene_cards: list[SceneCard] = []

        self._pipeline_thread: QThread | None = None
        self._pipeline_worker: PipelineWorker | None = None
        self._split_thread: QThread | None = None
        self._split_worker: ScriptSplitWorker | None = None

        self._build_ui()

    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        # --- Header ---------------------------------------------------------
        header = QFrame()
        header.setObjectName("Header")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(20, 14, 20, 14)
        title = QLabel("AI Video Tool")
        title.setObjectName("Title")
        subtitle = QLabel("Faceless YouTube Shorts / TikTok automation — Hybrid (Fast + Design)")
        subtitle.setObjectName("Subtitle")
        title_box = QVBoxLayout()
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        h_layout.addLayout(title_box)
        h_layout.addStretch(1)

        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["fast — Pexels + Ken Burns", "design — Gemini HTML + Playwright"])
        self.mode_combo.setCurrentIndex(0 if self.settings.render_mode == "fast" else 1)
        self.mode_combo.setMinimumWidth(280)
        h_layout.addWidget(QLabel("Mode:"))
        h_layout.addWidget(self.mode_combo)

        self.settings_button = QPushButton("⚙ AI Setting")
        self.settings_button.clicked.connect(self.on_open_settings)
        h_layout.addWidget(self.settings_button)

        self.run_button = QPushButton("▶  Bắt đầu sản xuất")
        self.run_button.setObjectName("Primary")
        self.run_button.setMinimumWidth(220)
        self.run_button.clicked.connect(self.on_run_clicked)
        h_layout.addWidget(self.run_button)

        self.cancel_button = QPushButton("⏹ Huỷ")
        self.cancel_button.setMinimumWidth(80)
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.on_cancel_clicked)
        h_layout.addWidget(self.cancel_button)

        # --- Stage strip (B2 → B7) ------------------------------------------
        self.stage_strip = StageStrip()

        # --- Body splitter --------------------------------------------------
        self.project_sidebar = ProjectSidebar(self.config.output_dir)
        self.project_sidebar.setMinimumWidth(220)
        self.project_sidebar.setMaximumWidth(320)
        self.project_sidebar.project_selected.connect(self._on_project_selected)
        sidebar = self._build_sidebar()
        center = self._build_center()
        right = self._build_video_pane()

        body_split = QSplitter(Qt.Orientation.Horizontal)
        body_split.addWidget(self.project_sidebar)
        body_split.addWidget(sidebar)
        body_split.addWidget(center)
        body_split.addWidget(right)
        body_split.setStretchFactor(0, 0)
        body_split.setStretchFactor(1, 0)
        body_split.setStretchFactor(2, 1)
        body_split.setStretchFactor(3, 0)
        body_split.setSizes([240, 280, 760, 420])

        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        root_layout.addWidget(header)
        strip_wrap = QFrame()
        strip_wrap.setStyleSheet("background:#0B1220; border-bottom:1px solid #1E293B;")
        sw_layout = QHBoxLayout(strip_wrap)
        sw_layout.setContentsMargins(12, 8, 12, 8)
        strip_scroll = QScrollArea()
        strip_scroll.setWidgetResizable(True)
        strip_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        strip_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        strip_scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        strip_scroll.setFixedHeight(78)
        strip_scroll.setWidget(self.stage_strip)
        sw_layout.addWidget(strip_scroll, 1)
        root_layout.addWidget(strip_wrap)
        root_layout.addWidget(body_split, 1)
        self.setCentralWidget(root)

        # Status bar + progress
        status = QStatusBar()
        self.status_label = QLabel("Sẵn sàng.")
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setValue(0)
        self.progress.setMaximumWidth(300)
        status.addWidget(self.status_label, 1)
        status.addPermanentWidget(self.progress)
        self.setStatusBar(status)

        self._build_menu()
        self.stage_strip.reset(design=self._is_design_mode())

    # ------------------------------------------------------------------
    def _build_sidebar(self) -> QWidget:
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setMinimumWidth(260)
        side.setMaximumWidth(340)

        layout = QVBoxLayout(side)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(14)

        section = QLabel("CẤU HÌNH")
        section.setObjectName("SectionTitle")
        layout.addWidget(section)

        form = QFormLayout()
        form.setSpacing(8)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self.title_input = QPlainTextEdit("Tin tức 24h")
        self.title_input.setFixedHeight(34)
        form.addRow("Tiêu đề:", self.title_input)

        self.tts_combo = QComboBox()
        self.tts_combo.addItems(["gtts", "edge", "elevenlabs"])
        self.tts_combo.setCurrentText(self.config.tts_provider)
        form.addRow("TTS:", self.tts_combo)

        self.lang_combo = QComboBox()
        self.lang_combo.addItems(["vi", "en", "ja", "ko", "zh", "fr", "es"])
        self.lang_combo.setCurrentText(self.config.tts_lang)
        form.addRow("Ngôn ngữ:", self.lang_combo)

        self.image_combo = QComboBox()
        self.image_combo.addItems(["pexels", "unsplash", "local", "placeholder"])
        self.image_combo.setCurrentText(self.config.image_provider)
        form.addRow("Hình ảnh:", self.image_combo)

        self.min_words = QSpinBox()
        self.min_words.setRange(1, 30)
        self.min_words.setValue(4)
        form.addRow("Min từ/cảnh:", self.min_words)

        self.max_words = QSpinBox()
        self.max_words.setRange(8, 100)
        self.max_words.setValue(28)
        form.addRow("Max từ/cảnh:", self.max_words)

        layout.addLayout(form)

        # ---- Log panel takes the rest ----
        self.log_panel = LogPanel()
        layout.addWidget(self.log_panel, 1)

        info_section = QLabel("TRẠNG THÁI API")
        info_section.setObjectName("SectionTitle")
        layout.addWidget(info_section)

        self.api_status = QLabel(self._api_status_text())
        self.api_status.setWordWrap(True)
        self.api_status.setStyleSheet("color: #94A3B8; font-size: 11px;")
        layout.addWidget(self.api_status)

        return side

    def _build_center(self) -> QWidget:
        center = QWidget()
        layout = QVBoxLayout(center)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        section = QLabel("CHỦ ĐỀ VIDEO / JSON KỊCH BẢN")
        section.setObjectName("SectionTitle")
        layout.addWidget(section)

        hint = QLabel(
            "Hệ thống tự nhận diện: <b>văn bản thường = chủ đề</b> (Gemini sẽ viết kịch bản),"
            " <b>JSON hợp lệ = kịch bản thủ công</b>."
        )
        hint.setStyleSheet("color: #94A3B8; font-size: 11px;")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.script_edit = QPlainTextEdit()
        self.script_edit.setPlaceholderText(
            "Nhập chủ đề (vd: 'Tin tức Iran-Hormuz hôm nay') HOẶC dán JSON kịch bản…"
        )
        self.script_edit.setPlainText(SAMPLE_TEXT)
        self.script_edit.setMinimumHeight(160)
        layout.addWidget(self.script_edit, 0)

        scenes_header = QHBoxLayout()
        scene_section = QLabel("CẢNH (SCENES)")
        scene_section.setObjectName("SectionTitle")
        scenes_header.addWidget(scene_section)
        scenes_header.addStretch(1)
        self.split_button = QPushButton("Chia cảnh xem trước")
        self.split_button.clicked.connect(self.on_split_clicked)
        scenes_header.addWidget(self.split_button)
        layout.addLayout(scenes_header)

        self.scene_container = QWidget()
        self.scene_grid = QHBoxLayout(self.scene_container)
        self.scene_grid.setContentsMargins(4, 4, 4, 4)
        self.scene_grid.setSpacing(12)
        self.scene_grid.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setWidget(self.scene_container)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        layout.addWidget(scroll, 1)

        return center

    def _build_video_pane(self) -> QWidget:
        side = QFrame()
        side.setObjectName("Card")
        side.setMinimumWidth(380)

        layout = QVBoxLayout(side)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        title = QLabel("XEM TRƯỚC")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        self.video_widget = QVideoWidget()
        self.video_widget.setStyleSheet("background-color: #000; border-radius: 8px;")
        self.video_widget.setMinimumSize(340, 600)
        layout.addWidget(self.video_widget, 1)

        self.media_player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.media_player.setAudioOutput(self.audio_output)
        self.media_player.setVideoOutput(self.video_widget)

        controls = QHBoxLayout()
        self.play_button = QPushButton("▶ Play")
        self.play_button.clicked.connect(self.on_play_pause)
        controls.addWidget(self.play_button)
        self.open_folder_button = QPushButton("📂 Mở thư mục")
        self.open_folder_button.clicked.connect(self.on_open_output)
        self.open_folder_button.setEnabled(False)
        controls.addWidget(self.open_folder_button)
        controls.addStretch(1)
        layout.addLayout(controls)

        self.video_path_label = QLabel("Chưa có video.")
        self.video_path_label.setStyleSheet("color: #94A3B8; font-size: 11px;")
        self.video_path_label.setWordWrap(True)
        layout.addWidget(self.video_path_label)

        return side

    def _build_menu(self) -> None:
        menubar = self.menuBar()
        file_menu = menubar.addMenu("&File")

        load = QAction("Load script…", self)
        load.triggered.connect(self.on_load_script)
        file_menu.addAction(load)

        save = QAction("Save script…", self)
        save.triggered.connect(self.on_save_script)
        file_menu.addAction(save)

        file_menu.addSeparator()
        settings_act = QAction("AI Setting…", self)
        settings_act.triggered.connect(self.on_open_settings)
        file_menu.addAction(settings_act)

        file_menu.addSeparator()
        quit_act = QAction("Quit", self)
        quit_act.triggered.connect(self.close)
        file_menu.addAction(quit_act)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _api_status_text(self) -> str:
        n_keys = len(self.settings.gemini_keys)
        lines = []
        if n_keys:
            lines.append(f"Gemini:    ✓ {n_keys} key (model: {self.settings.gemini_model})")
        else:
            lines.append("Gemini:    ✗ chưa có key (Design mode dùng template)")
        lines.append(f"Pexels:    {'✓ key' if self.config.has_pexels() else '✗ trống (placeholder)'}")
        lines.append(f"ElevenLabs:{'✓ key' if self.config.has_elevenlabs() else '✗ trống (gTTS)'}")
        lines.append(f"BGM:       {'✓ ' + Path(self.settings.bgm_path).name if self.settings.bgm_path else '✗ không'}")
        lines.append(f"Logo:      {'✓ ' + Path(self.settings.logo_path).name if self.settings.logo_path else '✗ không'}")
        lines.append(f"Output:    {self.config.output_dir}")
        return "\n".join(lines)

    def _is_design_mode(self) -> bool:
        return self.mode_combo.currentText().startswith("design")

    def _apply_form_to_config(self) -> None:
        self.config.tts_provider = self.tts_combo.currentText()
        self.config.tts_lang = self.lang_combo.currentText()
        self.config.image_provider = self.image_combo.currentText()
        self.config.render_mode = "design" if self._is_design_mode() else "fast"
        self.api_status.setText(self._api_status_text())

    def _script_options(self) -> ScriptOptions:
        return ScriptOptions(
            min_words_per_scene=self.min_words.value(),
            max_words_per_scene=self.max_words.value(),
        )

    def _clear_scenes(self) -> None:
        for card in self.scene_cards:
            card.setParent(None)
            card.deleteLater()
        self.scene_cards.clear()
        while self.scene_grid.count():
            item = self.scene_grid.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self.scene_grid.addStretch(1)

    def _populate_scenes(self, scenes: list[Scene]) -> None:
        self._clear_scenes()
        for scene in scenes:
            card = SceneCard(scene)
            self.scene_cards.append(card)
            self.scene_grid.insertWidget(self.scene_grid.count() - 1, card)

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------
    def on_open_settings(self) -> None:
        dlg = AISettingsDialog(self.settings, self)
        if dlg.exec():
            self.settings = dlg.collect()
            self.settings.save()
            self.settings.merge_into_config(self.config)
            self.tts_combo.setCurrentText(self.config.tts_provider)
            self.lang_combo.setCurrentText(self.config.tts_lang)
            self.image_combo.setCurrentText(self.config.image_provider)
            self.mode_combo.setCurrentIndex(
                0 if self.settings.render_mode == "fast" else 1
            )
            self.api_status.setText(self._api_status_text())
            self.log_panel.append(
                "ok",
                f"Đã lưu settings ({len(self.settings.gemini_keys)} Gemini key, "
                f"mode={self.settings.render_mode})",
            )

    def on_split_clicked(self) -> None:
        text = self.script_edit.toPlainText().strip()
        if not text:
            QMessageBox.warning(self, "Trống", "Bạn chưa nhập kịch bản.")
            return
        self.status_label.setText("Đang chia cảnh…")
        self.log_panel.append("info", "Tách thử kịch bản…")

        self._split_worker = ScriptSplitWorker(text, self._script_options())
        self._split_thread = run_in_thread(self._split_worker)

        def on_done(scenes: list[Scene]) -> None:
            self._populate_scenes(scenes)
            self.status_label.setText(f"✔ {len(scenes)} cảnh")
            self.log_panel.append("ok", f"Tách thành {len(scenes)} cảnh")
            self._split_thread.quit()  # type: ignore[union-attr]

        def on_fail(err: str) -> None:
            QMessageBox.critical(self, "Lỗi chia cảnh", err)
            self.log_panel.append("error", err.splitlines()[-1])
            self.status_label.setText("Lỗi.")
            self._split_thread.quit()  # type: ignore[union-attr]

        self._split_worker.finished.connect(on_done)
        self._split_worker.failed.connect(on_fail)
        self._split_thread.start()

    def on_run_clicked(self) -> None:
        text = self.script_edit.toPlainText().strip()
        if not text:
            QMessageBox.warning(self, "Trống", "Bạn chưa nhập kịch bản.")
            return
        self._apply_form_to_config()

        title = self.title_input.toPlainText().strip() or "project"
        mode = "design" if self._is_design_mode() else "fast"

        if mode == "design" and not self.settings.gemini_keys:
            ans = QMessageBox.question(
                self,
                "Thiếu Gemini key",
                "Design mode cần Gemini API key để sinh HTML.\n\n"
                "Bạn chưa nhập key — vẫn tiếp tục với template fallback?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if ans != QMessageBox.StandardButton.Yes:
                return

        self.run_button.setEnabled(False)
        self.split_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.progress.setValue(0)
        self.status_label.setText("Bắt đầu pipeline…")
        self.stage_strip.reset(design=(mode == "design"))
        self.log_panel.append("info", f"=== Pipeline START ({mode}) — {title} ===")

        # Pre-split for live UI feedback (Fast mode only — Design uses Gemini topic agent)
        if mode == "fast":
            from ai_video_tool.agents.script_agent import ScriptAgent
            scenes = ScriptAgent(self._script_options()).split(text)
            self._populate_scenes(scenes)

        worker = PipelineWorker(
            text=text,
            title=title,
            config=self.config,
            script_options=self._script_options(),
            mode=mode,
        )
        thread = run_in_thread(worker)

        worker.progress.connect(self._on_progress)
        worker.stage.connect(self.stage_strip.set_status)
        worker.log.connect(self.log_panel.append)
        worker.scenes_ready.connect(self._populate_scenes)
        worker.scene_updated.connect(self._on_scene_updated)
        worker.finished.connect(self._on_pipeline_done)
        worker.failed.connect(self._on_pipeline_failed)
        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)

        self._pipeline_worker = worker
        self._pipeline_thread = thread
        thread.start()

    def _on_progress(self, msg: str, frac: float) -> None:
        self.progress.setValue(int(frac * 1000))
        self.status_label.setText(msg)

    def _on_scene_updated(self, idx: int) -> None:
        if 1 <= idx <= len(self.scene_cards):
            self.scene_cards[idx - 1].update_from_scene()

    def _on_pipeline_done(self, project: Project) -> None:
        self.project = project
        self.run_button.setEnabled(True)
        self.split_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.progress.setValue(1000)
        self.project_sidebar.refresh()
        self.status_label.setText(f"✔ Xong: {project.final_video}")
        if project.final_video and Path(project.final_video).exists():
            self.media_player.setSource(QUrl.fromLocalFile(str(project.final_video)))
            self.video_path_label.setText(str(project.final_video))
            self.open_folder_button.setEnabled(True)
            self.media_player.play()
        for card in self.scene_cards:
            card.update_from_scene()

    def _on_pipeline_failed(self, err: str) -> None:
        self.run_button.setEnabled(True)
        self.split_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.status_label.setText("Lỗi pipeline.")
        self.project_sidebar.refresh()
        QMessageBox.critical(self, "Pipeline failed", err)

    def on_cancel_clicked(self) -> None:
        worker = getattr(self, "_pipeline_worker", None)
        if worker is None:
            return
        with contextlib.suppress(RuntimeError, AttributeError):
            worker.cancel()
        self.log_panel.append("warn", "⏹ Đã yêu cầu huỷ — sẽ dừng sau bước hiện tại.")
        self.status_label.setText("Đang huỷ…")
        self.cancel_button.setEnabled(False)

    def _on_project_selected(self, path: Path) -> None:
        # Try to load the most recent .mp4 from the selected project workspace.
        mp4s = sorted(path.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not mp4s:
            self.log_panel.append("warn", f"Project {path.name}: chưa có video.")
            return
        target = mp4s[0]
        self.media_player.setSource(QUrl.fromLocalFile(str(target)))
        self.video_path_label.setText(str(target))
        self.open_folder_button.setEnabled(True)
        self.log_panel.append("info", f"Đã chọn project: {path.name}")

    # ------------------------------------------------------------------
    def on_play_pause(self) -> None:
        state = self.media_player.playbackState()
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.media_player.pause()
            self.play_button.setText("▶ Play")
        else:
            self.media_player.play()
            self.play_button.setText("⏸ Pause")

    def on_open_output(self) -> None:
        if self.project and self.project.workspace.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.project.workspace)))

    def on_load_script(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Load script", "", "Text files (*.txt *.md *.json);;All files (*)"
        )
        if path:
            self.script_edit.setPlainText(Path(path).read_text(encoding="utf-8"))

    def on_save_script(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Save script", "script.txt", "Text files (*.txt *.json)"
        )
        if path:
            Path(path).write_text(self.script_edit.toPlainText(), encoding="utf-8")
