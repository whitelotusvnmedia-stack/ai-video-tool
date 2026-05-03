"""Main application window."""
from __future__ import annotations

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
from ai_video_tool.ui.scene_card import SceneCard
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
        self.setWindowTitle("AI Video Tool — Faceless Shorts/TikTok Generator")
        self.resize(1480, 900)

        self.project: Project | None = None
        self.scene_cards: list[SceneCard] = []

        self._pipeline_thread: QThread | None = None
        self._pipeline_worker: PipelineWorker | None = None
        self._split_thread: QThread | None = None
        self._split_worker: ScriptSplitWorker | None = None

        self._build_ui()

    # ------------------------------------------------------------------
    # UI scaffolding
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        # Header
        header = QFrame()
        header.setObjectName("Header")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(20, 14, 20, 14)
        title = QLabel("AI Video Tool")
        title.setObjectName("Title")
        subtitle = QLabel("Faceless YouTube Shorts / TikTok automation")
        subtitle.setObjectName("Subtitle")
        title_box = QVBoxLayout()
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        h_layout.addLayout(title_box)
        h_layout.addStretch(1)
        self.run_button = QPushButton("▶  Bắt đầu sản xuất")
        self.run_button.setObjectName("Primary")
        self.run_button.setMinimumWidth(220)
        self.run_button.clicked.connect(self.on_run_clicked)
        h_layout.addWidget(self.run_button)

        # Sidebar
        sidebar = self._build_sidebar()

        # Center: script + scenes
        center = self._build_center()

        # Right: video preview
        right = self._build_video_pane()

        body_split = QSplitter(Qt.Orientation.Horizontal)
        body_split.addWidget(sidebar)
        body_split.addWidget(center)
        body_split.addWidget(right)
        body_split.setStretchFactor(0, 0)
        body_split.setStretchFactor(1, 1)
        body_split.setStretchFactor(2, 0)
        body_split.setSizes([260, 820, 400])

        root = QWidget()
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        root_layout.addWidget(header)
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

        # Menu
        self._build_menu()

    def _build_sidebar(self) -> QWidget:
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setMinimumWidth(240)
        side.setMaximumWidth(320)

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

        layout.addStretch(1)

        info_section = QLabel("TRẠNG THÁI")
        info_section.setObjectName("SectionTitle")
        layout.addWidget(info_section)

        self.api_status = QLabel(self._api_status_text())
        self.api_status.setWordWrap(True)
        self.api_status.setStyleSheet("color: #94A3B8; font-size: 12px;")
        layout.addWidget(self.api_status)

        return side

    def _build_center(self) -> QWidget:
        center = QWidget()
        layout = QVBoxLayout(center)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        section = QLabel("KỊCH BẢN")
        section.setObjectName("SectionTitle")
        layout.addWidget(section)

        self.script_edit = QPlainTextEdit()
        self.script_edit.setPlaceholderText("Dán kịch bản tin tức của bạn vào đây…")
        self.script_edit.setPlainText(SAMPLE_TEXT)
        self.script_edit.setMinimumHeight(180)
        self.script_edit.textChanged.connect(self._on_text_changed)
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

        # Scrollable scene grid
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
        side.setMinimumWidth(360)

        layout = QVBoxLayout(side)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        title = QLabel("XEM TRƯỚC")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        self.video_widget = QVideoWidget()
        self.video_widget.setStyleSheet(
            "background-color: #000; border-radius: 8px;"
        )
        self.video_widget.setMinimumSize(320, 568)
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

        quit_act = QAction("Quit", self)
        quit_act.triggered.connect(self.close)
        file_menu.addAction(quit_act)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _api_status_text(self) -> str:
        lines = []
        lines.append(f"Pexels:   {'✓ key' if self.config.has_pexels() else '✗ trống (placeholder)'}")
        lines.append(
            f"ElevenLabs: {'✓ key' if self.config.has_elevenlabs() else '✗ trống (gTTS)'}"
        )
        lines.append(f"Output:   {self.config.output_dir}")
        return "\n".join(lines)

    def _apply_form_to_config(self) -> None:
        self.config.tts_provider = self.tts_combo.currentText()
        self.config.tts_lang = self.lang_combo.currentText()
        self.config.image_provider = self.image_combo.currentText()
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
        # Drop & re-add the trailing stretch
        while self.scene_grid.count():
            item = self.scene_grid.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self.scene_grid.addStretch(1)

    def _populate_scenes(self, scenes: list[Scene]) -> None:
        self._clear_scenes()
        # Insert before the trailing stretch
        for scene in scenes:
            card = SceneCard(scene)
            self.scene_cards.append(card)
            self.scene_grid.insertWidget(self.scene_grid.count() - 1, card)

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------
    def _on_text_changed(self) -> None:
        # Debounced re-split could go here. For now just enable the button.
        pass

    def on_split_clicked(self) -> None:
        text = self.script_edit.toPlainText().strip()
        if not text:
            QMessageBox.warning(self, "Trống", "Bạn chưa nhập kịch bản.")
            return
        self.status_label.setText("Đang chia cảnh…")

        self._split_worker = ScriptSplitWorker(text, self._script_options())
        self._split_thread = run_in_thread(self._split_worker)

        def on_done(scenes: list[Scene]) -> None:
            self._populate_scenes(scenes)
            self.status_label.setText(f"✔ {len(scenes)} cảnh")
            self._split_thread.quit()  # type: ignore[union-attr]

        def on_fail(err: str) -> None:
            QMessageBox.critical(self, "Lỗi chia cảnh", err)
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
        self.run_button.setEnabled(False)
        self.split_button.setEnabled(False)
        self.progress.setValue(0)
        self.status_label.setText("Bắt đầu pipeline…")

        # Pre-split for live UI feedback
        from ai_video_tool.agents.script_agent import ScriptAgent
        scenes = ScriptAgent(self._script_options()).split(text)
        self._populate_scenes(scenes)

        worker = PipelineWorker(
            text=text, title=title, config=self.config,
            script_options=self._script_options(),
        )
        thread = run_in_thread(worker)

        worker.progress.connect(self._on_progress)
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
        self.progress.setValue(1000)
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
        self.status_label.setText("Lỗi pipeline.")
        QMessageBox.critical(self, "Pipeline failed", err)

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
            self, "Load script", "", "Text files (*.txt *.md);;All files (*)"
        )
        if path:
            self.script_edit.setPlainText(Path(path).read_text(encoding="utf-8"))

    def on_save_script(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Save script", "script.txt", "Text files (*.txt)"
        )
        if path:
            Path(path).write_text(self.script_edit.toPlainText(), encoding="utf-8")
