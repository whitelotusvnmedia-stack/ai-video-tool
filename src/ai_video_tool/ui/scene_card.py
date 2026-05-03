"""SceneCard widget — one card per scene in the grid."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QFrame, QLabel, QSizePolicy, QVBoxLayout

from ai_video_tool.models import Scene


class SceneCard(QFrame):
    THUMB_W = 200
    THUMB_H = 356  # ≈ 9:16

    def __init__(self, scene: Scene, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.scene = scene

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)

        self.title = QLabel(f"Cảnh {scene.index}")
        self.title.setObjectName("Title")
        self.title.setStyleSheet("font-size: 14px; font-weight: 600;")
        layout.addWidget(self.title)

        self.thumb = QLabel("⏳ Loading…")
        self.thumb.setFixedSize(self.THUMB_W, self.THUMB_H)
        self.thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb.setStyleSheet(
            "background-color: #0B1220; border: 1px solid #334155; border-radius: 8px;"
        )
        layout.addWidget(self.thumb, alignment=Qt.AlignmentFlag.AlignHCenter)

        self.text_lbl = QLabel(scene.text)
        self.text_lbl.setWordWrap(True)
        self.text_lbl.setMaximumWidth(self.THUMB_W)
        self.text_lbl.setStyleSheet("color: #CBD5E1; font-size: 12px;")
        layout.addWidget(self.text_lbl)

        self.meta = QLabel("—")
        self.meta.setObjectName("Subtitle")
        self.meta.setStyleSheet("color: #94A3B8; font-size: 11px;")
        layout.addWidget(self.meta)

    # -------------------------------------------------------------------
    def update_from_scene(self) -> None:
        self.text_lbl.setText(self.scene.text)
        if self.scene.image_path and Path(self.scene.image_path).exists():
            pix = QPixmap(str(self.scene.image_path))
            if not pix.isNull():
                pix = pix.scaled(
                    self.THUMB_W,
                    self.THUMB_H,
                    Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                    Qt.TransformationMode.SmoothTransformation,
                )
                self.thumb.setPixmap(pix)
        meta_parts: list[str] = []
        if self.scene.duration > 0:
            meta_parts.append(f"⏱ {self.scene.duration:.1f}s")
        if self.scene.audio_path and Path(self.scene.audio_path).exists():
            meta_parts.append("🔊")
        if self.scene.word_timings:
            meta_parts.append(f"{len(self.scene.word_timings)} từ")
        self.meta.setText("   ".join(meta_parts) if meta_parts else "—")
