"""Widget gallery that the stylesheet under edit is applied to."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollBar,
    QSlider,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

__all__ = ["PreviewPanel"]


class PreviewPanel(QWidget):
    """A panel of representative widgets, styled as a whole.

    ``set_stylesheet`` applies the stylesheet to this widget and therefore to
    every child, which is what makes it a live preview of a theme.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("previewPanel")
        self.setMinimumWidth(430)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)
        outer.setSpacing(10)

        columns = QHBoxLayout()
        columns.setSpacing(10)
        columns.addLayout(self._controls_column(), 1)
        columns.addLayout(self._content_column(), 1)
        outer.addLayout(columns)
        outer.addWidget(self._progress_row())

    # -- building blocks ------------------------------------------------------

    @staticmethod
    def _group(title: str, inner: QVBoxLayout) -> QGroupBox:
        box = QGroupBox(title)
        box.setLayout(inner)
        return box

    def _buttons_group(self) -> QGroupBox:
        inner = QVBoxLayout()
        inner.addWidget(QPushButton("Default button"))
        inner.addWidget(QPushButton("Another button"))
        disabled = QPushButton("Disabled button")
        disabled.setEnabled(False)
        inner.addWidget(disabled)
        inner.addStretch(1)
        return self._group("Buttons", inner)

    def _inputs_group(self) -> QGroupBox:
        inner = QVBoxLayout()
        line = QLineEdit("Editable text")
        line.setObjectName("lineEdit")
        inner.addWidget(line)

        combo = QComboBox()
        combo.setObjectName("comboBox")
        combo.addItems(["Alpha", "Beta", "Gamma"])
        inner.addWidget(combo)

        spin = QSpinBox()
        spin.setValue(42)
        inner.addWidget(spin)

        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setValue(60)
        inner.addWidget(slider)

        inner.addWidget(QCheckBox("Checked option", checked=True))
        inner.addWidget(QCheckBox("Unchecked option"))
        inner.addWidget(QRadioButton("Radio selected", checked=True))
        inner.addWidget(QRadioButton("Radio option"))
        inner.addStretch(1)
        return self._group("Inputs", inner)

    def _controls_column(self) -> QVBoxLayout:
        column = QVBoxLayout()
        column.setSpacing(10)
        column.addWidget(self._buttons_group())
        column.addWidget(self._inputs_group(), 1)
        return column

    def _content_column(self) -> QVBoxLayout:
        tabs = QTabWidget()
        first = QLabel("First tab content")
        first.setAlignment(Qt.AlignmentFlag.AlignCenter)
        second = QLabel("Second tab content")
        second.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tabs.addTab(first, "Tab one")
        tabs.addTab(second, "Tab two")

        table = QTableWidget(3, 3)
        table.setObjectName("table")
        table.setHorizontalHeaderLabels(["Name", "Value", "State"])
        for row in range(3):
            for column, value in enumerate((f"row {row + 1}", str(row * 10), "ok")):
                table.setItem(row, column, QTableWidgetItem(value))
        table.setMaximumHeight(150)

        listing = QListWidget()
        listing.addItems(["First item", "Second item", "Third item"])
        listing.setCurrentRow(1)
        listing.setMaximumHeight(120)

        text = QTextEdit()
        text.setPlainText("Plain text area\nwith a couple of lines.")
        text.setMaximumHeight(110)

        column = QVBoxLayout()
        column.setSpacing(10)
        column.addWidget(tabs, 1)
        column.addWidget(table)
        column.addWidget(listing)
        column.addWidget(text)
        return column

    def _progress_row(self) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)

        progress = QProgressBar()
        progress.setValue(65)
        layout.addWidget(progress, 3)

        scroll = QScrollBar(Qt.Orientation.Horizontal)
        scroll.setValue(50)
        layout.addWidget(scroll, 2)
        return row

    # -- api ------------------------------------------------------------------

    def set_stylesheet(self, qss: str) -> None:
        """Apply ``qss`` to the preview (and all its children)."""
        self.setStyleSheet(qss)
