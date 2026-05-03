"""Pipeline stage strip — the "B2 → B7" status bar from the reference UI."""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

STAGES = [
    ("B2", "Kịch bản", "Tách / sinh kịch bản từ topic"),
    ("B3", "Asset", "Pexels / placeholder (Fast)"),
    ("B4", "TTS + SRT", "Giọng đọc + word timings"),
    ("B5", "HTML Scene", "Gemini sinh HTML (Design)"),
    ("B6", "Render", "Per-scene MP4"),
    ("B7", "Ghép & Mix", "Concat + BGM + Logo"),
]

# Status -> (color, glyph)
STATUS_STYLES = {
    "idle":    ("#475569", "○"),
    "running": ("#3B82F6", "●"),
    "ok":      ("#22C55E", "✓"),
    "failed":  ("#EF4444", "✗"),
    "skipped": ("#64748B", "—"),
}


class StageBox(QFrame):
    def __init__(self, stage_id: str, name: str, hint: str) -> None:
        super().__init__()
        self.setObjectName("StageBox")
        self.stage_id = stage_id
        self.status = "idle"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(2)

        head = QHBoxLayout()
        self.dot = QLabel("○")
        self.dot.setFixedWidth(20)
        head.addWidget(self.dot)

        self.title = QLabel(f"{stage_id} — {name}")
        self.title.setStyleSheet("font-weight: 700; font-size: 13px; color: #E2E8F0;")
        head.addWidget(self.title, 1)
        layout.addLayout(head)

        self.hint = QLabel(hint)
        self.hint.setStyleSheet("color: #94A3B8; font-size: 11px;")
        layout.addWidget(self.hint)

        self.setMinimumWidth(160)
        self.set_status("idle")

    def set_status(self, status: str) -> None:
        self.status = status
        color, glyph = STATUS_STYLES.get(status, STATUS_STYLES["idle"])
        self.dot.setText(glyph)
        self.dot.setStyleSheet(f"color: {color}; font-size: 18px; font-weight: 700;")
        border = color if status in ("running", "failed") else "#1E293B"
        self.setStyleSheet(
            f"#StageBox {{ background: #0F172A; "
            f"border: 1px solid {border}; border-radius: 10px; }}"
        )


class StageStrip(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.boxes: dict[str, StageBox] = {}

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        for stage_id, name, hint in STAGES:
            box = StageBox(stage_id, name, hint)
            self.boxes[stage_id] = box
            layout.addWidget(box)
            arrow = QLabel("→")
            arrow.setStyleSheet("color: #475569; font-size: 18px;")
            arrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(arrow)
        layout.takeAt(layout.count() - 1)  # remove trailing arrow

    def set_status(self, stage_id: str, status: str) -> None:
        box = self.boxes.get(stage_id)
        if box:
            box.set_status(status)

    def reset(self, design: bool = False) -> None:
        for sid, box in self.boxes.items():
            if (not design and sid == "B5") or (design and sid == "B3"):
                box.set_status("skipped")
            else:
                box.set_status("idle")
