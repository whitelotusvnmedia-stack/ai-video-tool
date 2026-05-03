"""Dark mode QSS — designed to feel similar to the demo video shown by the user."""
from __future__ import annotations

DARK_QSS = """
* {
    color: #E5E7EB;
    font-family: "Segoe UI", "Inter", "DejaVu Sans", sans-serif;
    font-size: 14px;
}
QMainWindow, QWidget {
    background-color: #0F172A;
}
QFrame#Card {
    background-color: #1E293B;
    border: 1px solid #334155;
    border-radius: 12px;
}
QFrame#Sidebar {
    background-color: #111827;
    border-right: 1px solid #1F2937;
}
QFrame#Header {
    background-color: #0B1220;
    border-bottom: 1px solid #1F2937;
}
QLabel#Title {
    color: #F9FAFB;
    font-size: 20px;
    font-weight: 700;
}
QLabel#Subtitle {
    color: #94A3B8;
    font-size: 12px;
}
QLabel#SectionTitle {
    color: #CBD5E1;
    font-size: 13px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.4px;
}
QPlainTextEdit, QTextEdit, QLineEdit {
    background-color: #0B1220;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 10px;
    selection-background-color: #6366F1;
}
QPlainTextEdit:focus, QTextEdit:focus, QLineEdit:focus {
    border: 1px solid #6366F1;
}
QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #0B1220;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 6px 10px;
    min-height: 28px;
}
QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {
    border-color: #475569;
}
QComboBox QAbstractItemView {
    background-color: #111827;
    border: 1px solid #334155;
    selection-background-color: #312E81;
    color: #E5E7EB;
}
QPushButton {
    background-color: #1E293B;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 8px 16px;
    color: #E5E7EB;
}
QPushButton:hover {
    background-color: #334155;
    border-color: #475569;
}
QPushButton:pressed {
    background-color: #1F2937;
}
QPushButton#Primary {
    background-color: #6366F1;
    border: 1px solid #6366F1;
    color: #FFFFFF;
    font-weight: 600;
}
QPushButton#Primary:hover {
    background-color: #4F46E5;
    border-color: #4F46E5;
}
QPushButton#Primary:pressed {
    background-color: #4338CA;
}
QPushButton:disabled {
    background-color: #1E293B;
    color: #64748B;
}
QProgressBar {
    background-color: #0B1220;
    border: 1px solid #334155;
    border-radius: 8px;
    text-align: center;
    color: #E5E7EB;
    height: 22px;
}
QProgressBar::chunk {
    background-color: #6366F1;
    border-radius: 6px;
}
QScrollBar:vertical {
    background: #0F172A;
    width: 10px;
}
QScrollBar::handle:vertical {
    background: #334155;
    min-height: 24px;
    border-radius: 5px;
}
QScrollBar::handle:vertical:hover {
    background: #475569;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar:horizontal {
    background: #0F172A;
    height: 10px;
}
QScrollBar::handle:horizontal {
    background: #334155;
    min-width: 24px;
    border-radius: 5px;
}
QStatusBar {
    background-color: #0B1220;
    color: #94A3B8;
}
QSplitter::handle {
    background-color: #1F2937;
}
QToolTip {
    background-color: #1E293B;
    color: #E5E7EB;
    border: 1px solid #334155;
    padding: 4px;
}
"""
