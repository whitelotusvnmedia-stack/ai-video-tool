"""Qt application bootstrap."""
from __future__ import annotations

import sys

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QApplication

from ai_video_tool.config import get_config
from ai_video_tool.ui.main_window import MainWindow
from ai_video_tool.ui.styles import DARK_QSS


def run_app(argv: list[str] | None = None) -> int:
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("AI Video Tool")
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_QSS)

    window = MainWindow(config=get_config())
    window.show()
    return app.exec()
