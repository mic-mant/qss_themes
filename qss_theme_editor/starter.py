"""The stylesheet a new theme starts from.

``ThemeRegistry.create`` writes :data:`STARTER_QSS` into a fresh theme
directory, so "Create new" hands the user a theme that already styles every
component the editor supports instead of an empty file that leaves half the
window on the platform look.

The rules come from the same palette-driven rules the ``complete_themes``
maintenance script uses; :data:`STARTER_PALETTE` is the neutral light palette
they were generated from.
"""

from __future__ import annotations

__all__ = ["STARTER_PALETTE", "STARTER_QSS", "starter_stylesheet"]

#: The neutral palette the starter rules were built from.
STARTER_PALETTE = {
    'base': '#f4f4f4',
    'panel': '#fbfbfb',
    'field': '#ffffff',
    'alt': '#ececec',
    'text': '#1f1f1f',
    'border': '#c8c8c8',
    'accent': '#2f6fdf',
}

STARTER_QSS = """\
/* Starter - a neutral base theme
 * Every component the editor supports has a rule here, so nothing falls back
 * to the platform look. Change the colours, or replace the rules entirely.
 */

QCalendarWidget {
    background-color: #ffffff;
    color: #1f1f1f;
}

QCheckBox {
    color: #1f1f1f;
    spacing: 6px;
}

QColorDialog {
    background-color: #f4f4f4;
    color: #1f1f1f;
}

QComboBox {
    background-color: #ffffff;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    border-radius: 3px;
    padding: 3px 6px;
    selection-background-color: #2f6fdf;
}

QComboBox QAbstractItemView {
    background-color: #ffffff;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    selection-background-color: #2f6fdf;
}

QDateEdit {
    background-color: #ffffff;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    border-radius: 3px;
    padding: 2px 4px;
    selection-background-color: #2f6fdf;
}

QDateTimeEdit {
    background-color: #ffffff;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    border-radius: 3px;
    padding: 2px 4px;
    selection-background-color: #2f6fdf;
}

QDial {
    background-color: transparent;
}

QDialog {
    background-color: #f4f4f4;
    color: #1f1f1f;
}

QDialogButtonBox {
    background: transparent;
}

QDialogButtonBox QPushButton {
    min-width: 84px;
}

QDockWidget {
    background-color: #fbfbfb;
    color: #1f1f1f;
}

QDockWidget::title {
    background-color: #ffffff;
    padding: 4px;
}

QDoubleSpinBox {
    background-color: #ffffff;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    border-radius: 3px;
    padding: 2px 4px;
    selection-background-color: #2f6fdf;
}

QFileDialog {
    background-color: #f4f4f4;
    color: #1f1f1f;
}

QFileDialog QListView, QFileDialog QTreeView {
    background-color: #ffffff;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    selection-background-color: #2f6fdf;
}

QFontComboBox {
    background-color: #ffffff;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    border-radius: 3px;
    padding: 3px 6px;
    selection-background-color: #2f6fdf;
}

QFrame {
    background-color: #fbfbfb;
    color: #1f1f1f;
}

QGroupBox {
    background-color: #fbfbfb;
    border: 1px solid #c8c8c8;
    border-radius: 4px;
    color: #1f1f1f;
    margin-top: 8px;
    padding: 10px 8px 8px;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 8px;
    padding: 0 4px;
    color: #2f6fdf;
}

QHeaderView {
    background-color: #fbfbfb;
    border: none;
}

QHeaderView::section {
    background-color: #fbfbfb;
    color: #1f1f1f;
    border: none;
    border-right: 1px solid #c8c8c8;
    padding: 4px 6px;
}

QKeySequenceEdit {
    background-color: #ffffff;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    border-radius: 3px;
    padding: 2px 6px;
    selection-background-color: #2f6fdf;
}

QKeySequenceEdit QLineEdit {
    background: transparent;
    border: none;
}

QLCDNumber {
    background-color: #ffffff;
    color: #2f6fdf;
}

QLabel {
    color: #1f1f1f;
}

QLineEdit {
    background-color: #ffffff;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    border-radius: 3px;
    padding: 3px 6px;
    selection-background-color: #2f6fdf;
}

QListView {
    background-color: #ffffff;
    alternate-background-color: #ececec;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    selection-background-color: #2f6fdf;
    selection-color: #1f1f1f;
}

QListWidget {
    background-color: #ffffff;
    alternate-background-color: #ececec;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    selection-background-color: #2f6fdf;
    selection-color: #1f1f1f;
}

QMainWindow {
    background-color: #f4f4f4;
}

QMenu {
    background-color: #fbfbfb;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
}

QMenu::item {
    padding: 5px 18px;
}

QMenu::item:selected {
    background-color: #2f6fdf;
    color: #1f1f1f;
}

QMenuBar {
    background-color: #fbfbfb;
    color: #1f1f1f;
}

QMenuBar::item {
    background: transparent;
    padding: 4px 8px;
}

QMenuBar::item:selected {
    background-color: #2f6fdf;
}

QMessageBox {
    background-color: #fbfbfb;
    color: #1f1f1f;
}

QPlainTextEdit {
    background-color: #ffffff;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    border-radius: 3px;
    padding: 3px 6px;
    selection-background-color: #2f6fdf;
}

QProgressBar {
    background-color: #ffffff;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    border-radius: 4px;
    text-align: center;
}

QProgressBar::chunk {
    background-color: #2f6fdf;
    border-radius: 3px;
}

QPushButton {
    background-color: #ffffff;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    border-radius: 3px;
    padding: 3px 10px;
}

QPushButton:hover {
    background-color: #fbfbfb;
    border-color: #2f6fdf;
}

QPushButton:disabled {
    color: #ececec;
    border-color: #ececec;
}

QRadioButton {
    color: #1f1f1f;
    spacing: 6px;
}

QScrollArea {
    background-color: #f4f4f4;
    border: none;
}

QScrollBar {
    background-color: #ffffff;
    border: none;
}

QScrollBar:vertical {
    background: #ffffff;
    width: 12px;
    margin: 0;
    border: none;
}

QScrollBar::handle:vertical {
    background: #c8c8c8;
    border-radius: 4px;
    min-height: 24px;
}

QScrollBar::handle:vertical:hover {
    background: #2f6fdf;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

QScrollBar:horizontal {
    background: #ffffff;
    height: 12px;
    margin: 0;
    border: none;
}

QScrollBar::handle:horizontal {
    background: #c8c8c8;
    border-radius: 4px;
    min-width: 24px;
}

QScrollBar::handle:horizontal:hover {
    background: #2f6fdf;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}

QSlider {
    background-color: transparent;
}

QSlider::groove:horizontal {
    background: #ffffff;
    border: 1px solid #c8c8c8;
    border-radius: 2px;
    height: 4px;
}

QSlider::handle:horizontal {
    background: #2f6fdf;
    border-radius: 6px;
    width: 12px;
    height: 12px;
    margin: -4px 0;
}

QSlider::groove:vertical {
    background: #ffffff;
    border: 1px solid #c8c8c8;
    border-radius: 2px;
    width: 4px;
}

QSlider::handle:vertical {
    background: #2f6fdf;
    border-radius: 6px;
    width: 12px;
    height: 12px;
    margin: 0 -4px;
}

QSpinBox {
    background-color: #ffffff;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    border-radius: 3px;
    padding: 2px 4px;
    selection-background-color: #2f6fdf;
}

QSplitter {
    background-color: #f4f4f4;
}

QSplitter::handle {
    background-color: #c8c8c8;
}

QStatusBar {
    background-color: #fbfbfb;
    color: #1f1f1f;
}

QTabBar {
    background: transparent;
}

QTabBar::tab {
    background-color: #fbfbfb;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    padding: 5px 10px;
}

QTabBar::tab:selected {
    background-color: #ffffff;
    color: #2f6fdf;
}

QTabWidget {
    background-color: #f4f4f4;
}

QTabWidget::pane {
    background-color: #f4f4f4;
    border: 1px solid #c8c8c8;
}

QTableView {
    background-color: #ffffff;
    alternate-background-color: #ececec;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    selection-background-color: #2f6fdf;
    selection-color: #1f1f1f;
}

QTableWidget {
    background-color: #ffffff;
    alternate-background-color: #ececec;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    selection-background-color: #2f6fdf;
    selection-color: #1f1f1f;
}

QTextBrowser {
    background-color: #ffffff;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    border-radius: 3px;
    padding: 3px 6px;
    selection-background-color: #2f6fdf;
}

QTextEdit {
    background-color: #ffffff;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    border-radius: 3px;
    padding: 3px 6px;
    selection-background-color: #2f6fdf;
}

QTimeEdit {
    background-color: #ffffff;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    border-radius: 3px;
    padding: 2px 4px;
    selection-background-color: #2f6fdf;
}

QToolBar {
    background-color: #fbfbfb;
    border: none;
    spacing: 4px;
}

QToolBar::separator {
    background: #c8c8c8;
    width: 1px;
    margin: 2px 4px;
}

QToolBox {
    background-color: #fbfbfb;
}

QToolBox::tab {
    background-color: #ffffff;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    padding: 4px 8px;
}

QToolBox::tab:selected {
    color: #2f6fdf;
}

QToolButton {
    background-color: #ffffff;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    border-radius: 3px;
    padding: 3px 6px;
}

QToolButton:hover {
    background-color: #fbfbfb;
    border-color: #2f6fdf;
}

QToolButton:disabled {
    color: #ececec;
    border-color: #ececec;
}

QToolTip {
    background-color: #fbfbfb;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    padding: 3px 6px;
}

QTreeView {
    background-color: #ffffff;
    alternate-background-color: #ececec;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    selection-background-color: #2f6fdf;
    selection-color: #1f1f1f;
}

QTreeWidget {
    background-color: #ffffff;
    alternate-background-color: #ececec;
    color: #1f1f1f;
    border: 1px solid #c8c8c8;
    selection-background-color: #2f6fdf;
    selection-color: #1f1f1f;
}

QWidget {
    background-color: #f4f4f4;
    color: #1f1f1f;
}

QProgressBar {
    background-color: #ffffff;
    border: 1px solid #c8c8c8;
    border-radius: 3px;
    text-align: center;
    color: #1f1f1f;
}

QProgressBar::chunk {
    background-color: #2f6fdf;
    border-radius: 2px;
}

QPushButton:focus {
    outline: none;
}

QPushButton:default {
    border: 1px solid #2f6fdf;
}

QLCDNumber {
    background-color: #ffffff;
    color: #2f6fdf;
}

QCheckBox::indicator {
    width: 14px;
    height: 14px;
    border: 1px solid #c8c8c8;
    border-radius: 3px;
    background-color: #ffffff;
}

QCheckBox::indicator:checked {
    background-color: #2f6fdf;
    border-color: #2f6fdf;
}

QRadioButton::indicator {
    width: 14px;
    height: 14px;
    border-radius: 7px;
    border: 1px solid #c8c8c8;
    background-color: #ffffff;
}

QRadioButton::indicator:checked {
    background-color: #2f6fdf;
    border-color: #2f6fdf;
}

QListView {
    alternate-background-color: #ececec;
    selection-background-color: #2f6fdf;
    selection-color: #1f1f1f;
}

QListWidget {
    alternate-background-color: #ececec;
    selection-background-color: #2f6fdf;
    selection-color: #1f1f1f;
}

QTableView {
    alternate-background-color: #ececec;
    selection-background-color: #2f6fdf;
    selection-color: #1f1f1f;
}

QTableWidget {
    alternate-background-color: #ececec;
    selection-background-color: #2f6fdf;
    selection-color: #1f1f1f;
}

QTreeView {
    alternate-background-color: #ececec;
    selection-background-color: #2f6fdf;
    selection-color: #1f1f1f;
}

QTreeWidget {
    alternate-background-color: #ececec;
    selection-background-color: #2f6fdf;
    selection-color: #1f1f1f;
}
"""


def starter_stylesheet() -> str:
    """Return the starter stylesheet for a brand-new theme."""
    return STARTER_QSS
