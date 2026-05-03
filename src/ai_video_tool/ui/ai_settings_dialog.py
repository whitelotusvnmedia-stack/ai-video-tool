"""AI Setting dialog — paste multiple Gemini keys, choose model, set BGM/Logo."""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ai_video_tool.settings import UserSettings


class AISettingsDialog(QDialog):
    """Three-tab dialog: AI / Voice & Image / Output Mix."""

    def __init__(self, settings: UserSettings, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("AI Setting — Cấu hình API & Tham số")
        self.resize(640, 540)
        self.settings = settings

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)

        tabs = QTabWidget()
        tabs.addTab(self._build_ai_tab(), "AI")
        tabs.addTab(self._build_media_tab(), "Voice & Hình ảnh")
        tabs.addTab(self._build_mix_tab(), "Output / Mix")
        layout.addWidget(tabs, 1)

        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        btns.button(QDialogButtonBox.StandardButton.Save).setText("Lưu")
        btns.button(QDialogButtonBox.StandardButton.Cancel).setText("Hủy")
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    # ------------------------------------------------------------------
    def _build_ai_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        layout.addWidget(QLabel("<b>Gemini API keys</b> — mỗi dòng 1 key (sẽ dùng luân phiên):"))

        self.keys_edit = QPlainTextEdit()
        self.keys_edit.setPlaceholderText(
            "AIzaSyA-key-1...\n"
            "AIzaSyB-key-2...\n"
            "AIzaSyC-key-3...\n\n"
            "Hệ thống sẽ tự xoay key khi gặp lỗi quota (429)."
        )
        self.keys_edit.setStyleSheet("font-family: monospace; font-size: 12px;")
        self.keys_edit.setPlainText("\n".join(self.settings.gemini_keys))
        layout.addWidget(self.keys_edit, 1)

        info = QLabel(
            "<a href='https://aistudio.google.com/app/apikey' style='color:#60A5FA'>"
            "Lấy key miễn phí tại Google AI Studio →</a>"
        )
        info.setOpenExternalLinks(True)
        info.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        layout.addWidget(info)

        form = QFormLayout()
        form.setSpacing(8)
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.addItems([
            "gemini-flash-latest",
            "gemini-pro-latest",
            "gemini-2.5-flash",
            "gemini-2.5-pro",
            "gemini-2.5-flash-lite",
            "gemini-3-pro-preview",
            "gemini-3.1-pro-preview",
        ])
        self.model_combo.setCurrentText(self.settings.gemini_model)
        form.addRow("Model:", self.model_combo)

        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["fast", "design"])
        self.mode_combo.setCurrentText(self.settings.render_mode)
        form.addRow("Render mode:", self.mode_combo)

        layout.addLayout(form)
        return w

    # ------------------------------------------------------------------
    def _build_media_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(10)
        form.setContentsMargins(12, 12, 12, 12)

        self.tts_combo = QComboBox()
        self.tts_combo.addItems(["gtts", "edge", "elevenlabs"])
        self.tts_combo.setCurrentText(self.settings.tts_provider)
        form.addRow("TTS provider:", self.tts_combo)

        self.lang_combo = QComboBox()
        self.lang_combo.addItems(["vi", "en", "ja", "ko", "zh", "fr", "es"])
        self.lang_combo.setCurrentText(self.settings.tts_lang)
        form.addRow("Ngôn ngữ:", self.lang_combo)

        self.elevenlabs_key = QLineEdit(self.settings.elevenlabs_key)
        self.elevenlabs_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.elevenlabs_key.setPlaceholderText("sk_...")
        form.addRow("ElevenLabs API key:", self.elevenlabs_key)

        self.elevenlabs_voice = QLineEdit(self.settings.elevenlabs_voice_id)
        self.elevenlabs_voice.setPlaceholderText("21m00Tcm4TlvDq8ikWAM")
        form.addRow("ElevenLabs voice ID:", self.elevenlabs_voice)

        self.image_combo = QComboBox()
        self.image_combo.addItems(["pexels", "unsplash", "local", "placeholder"])
        self.image_combo.setCurrentText(self.settings.image_provider)
        form.addRow("Image provider:", self.image_combo)

        self.pexels_key = QLineEdit(self.settings.pexels_key)
        self.pexels_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.pexels_key.setPlaceholderText("Pexels API key")
        form.addRow("Pexels API key:", self.pexels_key)

        return w

    # ------------------------------------------------------------------
    def _build_mix_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setSpacing(10)
        form.setContentsMargins(12, 12, 12, 12)

        self.bgm_path = QLineEdit(self.settings.bgm_path)
        self.bgm_path.setPlaceholderText("Đường dẫn file MP3/WAV (tùy chọn)")
        bgm_row = QHBoxLayout()
        bgm_row.addWidget(self.bgm_path, 1)
        bgm_btn = QPushButton("Chọn…")
        bgm_btn.clicked.connect(self._browse_bgm)
        bgm_row.addWidget(bgm_btn)
        form.addRow("BGM (nhạc nền):", bgm_row)

        self.bgm_volume = QDoubleSpinBox()
        self.bgm_volume.setRange(0.0, 1.0)
        self.bgm_volume.setSingleStep(0.05)
        self.bgm_volume.setDecimals(2)
        self.bgm_volume.setValue(self.settings.background_music_volume)
        form.addRow("BGM volume:", self.bgm_volume)

        self.logo_path = QLineEdit(self.settings.logo_path)
        self.logo_path.setPlaceholderText("Đường dẫn file PNG (tùy chọn)")
        logo_row = QHBoxLayout()
        logo_row.addWidget(self.logo_path, 1)
        logo_btn = QPushButton("Chọn…")
        logo_btn.clicked.connect(self._browse_logo)
        logo_row.addWidget(logo_btn)
        form.addRow("Logo overlay:", logo_row)

        return w

    # ------------------------------------------------------------------
    def _browse_bgm(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Chọn nhạc nền", "", "Audio (*.mp3 *.wav *.m4a *.aac *.ogg)"
        )
        if path:
            self.bgm_path.setText(path)

    def _browse_logo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Chọn logo", "", "Images (*.png *.jpg *.jpeg *.webp)"
        )
        if path:
            self.logo_path.setText(path)

    # ------------------------------------------------------------------
    def collect(self) -> UserSettings:
        keys = [
            line.strip()
            for line in self.keys_edit.toPlainText().splitlines()
            if line.strip()
        ]
        return UserSettings(
            gemini_keys=keys,
            gemini_model=self.model_combo.currentText().strip(),
            pexels_key=self.pexels_key.text().strip(),
            elevenlabs_key=self.elevenlabs_key.text().strip(),
            elevenlabs_voice_id=self.elevenlabs_voice.text().strip()
                or "21m00Tcm4TlvDq8ikWAM",
            render_mode=self.mode_combo.currentText(),
            tts_provider=self.tts_combo.currentText(),
            tts_lang=self.lang_combo.currentText(),
            image_provider=self.image_combo.currentText(),
            bgm_path=self.bgm_path.text().strip(),
            logo_path=self.logo_path.text().strip(),
            background_music_volume=float(self.bgm_volume.value()),
            seconds_per_scene=self.settings.seconds_per_scene,
            target_total_seconds=self.settings.target_total_seconds,
        )
