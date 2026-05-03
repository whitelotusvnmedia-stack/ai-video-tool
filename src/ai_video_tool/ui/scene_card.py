"""SceneCard widget — one card per scene, with 4-status badges (Audio/SRT/HTML/Video)."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout

from ai_video_tool.models import Scene


class StatusBadge(QLabel):
    """Tiny pill: ✓ Audio / ○ SRT / etc."""

    def __init__(self, label: str) -> None:
        super().__init__()
        self.label = label
        self.setText(f"○ {label}")
        self.setMinimumHeight(20)
        self._set("idle")

    def _set(self, status: str) -> None:
        self.status = status
        if status == "ok":
            color, fg, glyph = "#14532D", "#86EFAC", "✓"
        elif status == "running":
            color, fg, glyph = "#1E3A8A", "#93C5FD", "●"
        elif status == "failed":
            color, fg, glyph = "#7F1D1D", "#FCA5A5", "✗"
        else:
            color, fg, glyph = "#1E293B", "#64748B", "○"
        self.setText(f" {glyph} {self.label} ")
        self.setStyleSheet(
            f"background:{color}; color:{fg}; border-radius:8px;"
            " font-size:10px; font-weight:600; padding:1px 6px;"
        )

    def set_status(self, status: str) -> None:
        self._set(status)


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

        # Header: title + overall status
        header = QHBoxLayout()
        self.title = QLabel(f"Cảnh {scene.index}")
        self.title.setStyleSheet("font-size: 13px; font-weight: 700; color: #F1F5F9;")
        header.addWidget(self.title)
        header.addStretch(1)
        self.overall = QLabel("Chờ")
        self.overall.setStyleSheet(
            "background:#1E293B; color:#64748B; border-radius:6px;"
            " padding:2px 6px; font-size:10px; font-weight:600;"
        )
        header.addWidget(self.overall)
        layout.addLayout(header)

        # 4 status badges (matching reference UI)
        badges_row = QHBoxLayout()
        badges_row.setSpacing(4)
        self.badge_audio = StatusBadge("Audio")
        self.badge_srt = StatusBadge("SRT")
        self.badge_html = StatusBadge("HTML")
        self.badge_video = StatusBadge("Video")
        for b in (self.badge_audio, self.badge_srt, self.badge_html, self.badge_video):
            badges_row.addWidget(b)
        badges_row.addStretch(1)
        layout.addLayout(badges_row)

        # Thumbnail
        self.thumb = QLabel("Chưa có nội dung")
        self.thumb.setFixedSize(self.THUMB_W, self.THUMB_H)
        self.thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb.setStyleSheet(
            "background-color: #0B1220; border: 1px solid #1E293B;"
            " border-radius: 8px; color: #475569; font-size: 11px;"
        )
        layout.addWidget(self.thumb, alignment=Qt.AlignmentFlag.AlignHCenter)

        # Description text
        self.text_lbl = QLabel(scene.text)
        self.text_lbl.setWordWrap(True)
        self.text_lbl.setMaximumWidth(self.THUMB_W)
        self.text_lbl.setStyleSheet("color: #CBD5E1; font-size: 12px;")
        layout.addWidget(self.text_lbl)

        # Footer meta
        self.meta = QLabel("—")
        self.meta.setStyleSheet("color: #94A3B8; font-size: 11px;")
        layout.addWidget(self.meta)

    # ------------------------------------------------------------------
    def update_from_scene(self) -> None:
        self.text_lbl.setText(self.scene.text)

        # Thumbnail: prefer rendered video frame; fallback to image_path
        thumb_set = False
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
                thumb_set = True
        if not thumb_set and self.scene.html_ok:
            self.thumb.setText("HTML đã sinh\n(chờ render)")

        # Status badges
        self.badge_audio.set_status("ok" if self.scene.audio_ok else "idle")
        self.badge_srt.set_status("ok" if self.scene.srt_ok else "idle")
        self.badge_html.set_status("ok" if self.scene.html_ok else "idle")
        self.badge_video.set_status("ok" if self.scene.video_ok else "idle")

        # Overall pill
        if self.scene.video_ok:
            self.overall.setText("✓ Xong")
            self.overall.setStyleSheet(
                "background:#14532D; color:#86EFAC; border-radius:6px;"
                " padding:2px 6px; font-size:10px; font-weight:700;"
            )
        elif self.scene.audio_ok or self.scene.html_ok:
            self.overall.setText("Đang chạy")
            self.overall.setStyleSheet(
                "background:#1E3A8A; color:#93C5FD; border-radius:6px;"
                " padding:2px 6px; font-size:10px; font-weight:700;"
            )
        else:
            self.overall.setText("Chờ")
            self.overall.setStyleSheet(
                "background:#1E293B; color:#64748B; border-radius:6px;"
                " padding:2px 6px; font-size:10px; font-weight:600;"
            )

        # Meta
        meta_parts: list[str] = []
        if self.scene.duration > 0:
            meta_parts.append(f"⏱ {self.scene.duration:.1f}s")
        if self.scene.word_timings:
            meta_parts.append(f"{len(self.scene.word_timings)} từ")
        self.meta.setText("   ".join(meta_parts) if meta_parts else "—")
