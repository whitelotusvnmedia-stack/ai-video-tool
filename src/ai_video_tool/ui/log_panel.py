"""Live log panel — shows pipeline messages, key rotation, retries."""
from __future__ import annotations

from datetime import datetime

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QTextCursor
from PyQt6.QtWidgets import QFrame, QLabel, QPlainTextEdit, QVBoxLayout

LEVEL_COLORS = {
    "info":  "#94A3B8",
    "warn":  "#F59E0B",
    "error": "#EF4444",
    "ok":    "#22C55E",
    "debug": "#64748B",
}


class LogPanel(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("Card")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        title = QLabel("NHẬT KÝ XỬ LÝ")
        title.setObjectName("SectionTitle")
        layout.addWidget(title)

        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        font = QFont("monospace")
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.view.setFont(font)
        self.view.setStyleSheet(
            "background: #0B1220; color: #CBD5E1; border: 1px solid #1E293B;"
            " border-radius: 8px;"
        )
        layout.addWidget(self.view, 1)

    def append(self, level: str, message: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        color = LEVEL_COLORS.get(level, "#CBD5E1")
        prefix = level.upper().ljust(5)
        line = f"[{ts}] {prefix} {message}"
        self.view.appendPlainText(line)
        # Manually colour the last line by re-applying via cursor format
        cursor = self.view.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock, QTextCursor.MoveMode.KeepAnchor)
        fmt = cursor.charFormat()
        from PyQt6.QtGui import QColor
        fmt.setForeground(QColor(color))
        cursor.mergeCharFormat(fmt)
        sb = self.view.verticalScrollBar()
        sb.setValue(sb.maximum())

    def clear(self) -> None:
        self.view.clear()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_L and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.clear()
        else:
            super().keyPressEvent(event)
