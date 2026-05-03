"""Multi-project sidebar — lists all projects with their run status.

A project is just a subdirectory in the workspace root. Each project
remembers its last status via a small `.status.json` file.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

STATUS_STYLES = {
    "running":  ("#1E3A8A", "#93C5FD", "● Đang chạy"),
    "ok":       ("#14532D", "#86EFAC", "✓ Hoàn thành"),
    "failed":   ("#7F1D1D", "#FCA5A5", "✗ Lỗi"),
    "pending":  ("#1E293B", "#94A3B8", "○ Chờ"),
    "approval": ("#713F12", "#FCD34D", "⏳ Chờ duyệt"),
}


def write_project_status(workspace: Path, status: str, note: str = "") -> None:
    """Persist a small status file inside a project's workspace."""
    try:
        workspace.mkdir(parents=True, exist_ok=True)
        (workspace / ".status.json").write_text(
            json.dumps(
                {
                    "status": status,
                    "note": note,
                    "updated": datetime.now().isoformat(timespec="seconds"),
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    except OSError:
        pass


def read_project_status(workspace: Path) -> tuple[str, str]:
    """Return (status, note) for a project, or ('pending','') if no file."""
    f = workspace / ".status.json"
    if not f.exists():
        return ("pending", "")
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
        return (str(data.get("status", "pending")), str(data.get("note", "")))
    except (OSError, json.JSONDecodeError):
        return ("pending", "")


class ProjectSidebar(QFrame):
    """Left rail listing every workspace subdirectory with a status pill."""

    project_selected = pyqtSignal(Path)
    refresh_requested = pyqtSignal()

    def __init__(self, output_root: Path) -> None:
        super().__init__()
        self.setObjectName("Sidebar")
        self.output_root = output_root

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        head = QHBoxLayout()
        title = QLabel("DỰ ÁN")
        title.setObjectName("SectionTitle")
        head.addWidget(title)
        head.addStretch(1)
        self.refresh_btn = QPushButton("⟳")
        self.refresh_btn.setFixedWidth(28)
        self.refresh_btn.setToolTip("Làm mới")
        self.refresh_btn.clicked.connect(self.refresh)
        head.addWidget(self.refresh_btn)
        layout.addLayout(head)

        self.list = QListWidget()
        self.list.setStyleSheet(
            "QListWidget { background:#0B1220; border:1px solid #1E293B;"
            " border-radius:8px; padding:4px; }"
            " QListWidget::item { padding:8px; border-radius:6px; }"
            " QListWidget::item:selected { background:#1E3A8A; }"
        )
        self.list.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self.list, 1)

        self.refresh()

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        self.list.clear()
        if not self.output_root.exists():
            return
        projects = sorted(
            (p for p in self.output_root.iterdir() if p.is_dir()),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for proj in projects[:50]:
            status, note = read_project_status(proj)
            item = QListWidgetItem()
            widget = self._make_row(proj.name, status, note)
            item.setSizeHint(widget.sizeHint())
            item.setData(Qt.ItemDataRole.UserRole, str(proj))
            self.list.addItem(item)
            self.list.setItemWidget(item, widget)

    def _make_row(self, name: str, status: str, note: str) -> QFrame:
        row = QFrame()
        v = QVBoxLayout(row)
        v.setContentsMargins(2, 2, 2, 2)
        v.setSpacing(2)

        h = QHBoxLayout()
        n = QLabel(name)
        n.setStyleSheet("color:#E2E8F0; font-weight:600; font-size:12px;")
        h.addWidget(n, 1)

        bg, fg, label = STATUS_STYLES.get(status, STATUS_STYLES["pending"])
        pill = QLabel(label)
        pill.setStyleSheet(
            f"background:{bg}; color:{fg}; border-radius:8px;"
            " padding:1px 6px; font-size:10px; font-weight:600;"
        )
        h.addWidget(pill)
        v.addLayout(h)

        if note:
            n2 = QLabel(note)
            n2.setStyleSheet("color:#94A3B8; font-size:10px;")
            n2.setWordWrap(True)
            v.addWidget(n2)
        return row

    def _on_item_clicked(self, item: QListWidgetItem) -> None:
        path_str = item.data(Qt.ItemDataRole.UserRole)
        if path_str:
            self.project_selected.emit(Path(path_str))
