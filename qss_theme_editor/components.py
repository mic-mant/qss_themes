"""Sample widgets for the designer: one instance per Qt class the themes style."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QCalendarWidget,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDateEdit,
    QDateTimeEdit,
    QDial,
    QDialogButtonBox,
    QDockWidget,
    QDoubleSpinBox,
    QFileDialog,
    QFontComboBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QKeySequenceEdit,
    QLCDNumber,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMenu,
    QMenuBar,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QScrollBar,
    QSlider,
    QSpinBox,
    QSplitter,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QTabBar,
    QTabWidget,
    QTextBrowser,
    QTextEdit,
    QTimeEdit,
    QToolBar,
    QToolBox,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

__all__ = ["sample_widget", "SUPPORTED_CLASSES"]


def _frame() -> QWidget:
    frame = QFrame()
    frame.setMinimumSize(160, 60)
    return frame


def _label() -> QLabel:
    label = QLabel("Sample label")
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return label


def _button() -> QPushButton:
    return QPushButton("Sample button")


def _tool_button() -> QToolButton:
    return QToolButton(text="Tool")


def _check_box() -> QCheckBox:
    return QCheckBox("Checked", checked=True)


def _radio_button() -> QRadioButton:
    return QRadioButton("Selected", checked=True)


def _line_edit() -> QLineEdit:
    return QLineEdit("Sample text")


def _combo() -> QComboBox:
    combo = QComboBox()
    combo.addItems(["Alpha", "Beta", "Gamma"])
    return combo


def _spin_box() -> QSpinBox:
    spin = QSpinBox()
    spin.setValue(42)
    return spin


def _double_spin_box() -> QDoubleSpinBox:
    spin = QDoubleSpinBox()
    spin.setValue(1.5)
    return spin


def _slider() -> QSlider:
    slider = QSlider(Qt.Orientation.Horizontal)
    slider.setValue(60)
    return slider


def _dial() -> QDial:
    dial = QDial()
    dial.setValue(30)
    return dial


def _progress() -> QProgressBar:
    progress = QProgressBar()
    progress.setValue(60)
    return progress


def _scrollbar() -> QScrollBar:
    bar = QScrollBar(Qt.Orientation.Horizontal)
    bar.setValue(40)
    return bar


def _text_edit() -> QTextEdit:
    edit = QTextEdit()
    edit.setPlainText("Sample text content\nsecond line")
    edit.setMinimumHeight(90)
    return edit


def _plain_text_edit() -> QPlainTextEdit:
    edit = QPlainTextEdit()
    edit.setPlainText("Sample plain text\nsecond line")
    edit.setMinimumHeight(90)
    return edit


def _text_browser() -> QTextBrowser:
    browser = QTextBrowser()
    browser.setHtml("<p>Sample <b>rich text</b> content</p><p>Second paragraph</p>")
    browser.setMinimumHeight(90)
    return browser


def _tab_widget() -> QTabWidget:
    tabs = QTabWidget()
    tabs.addTab(QLabel("Page one"), "One")
    tabs.addTab(QLabel("Page two"), "Two")
    tabs.setMinimumHeight(110)
    return tabs


def _tab_bar() -> QTabBar:
    bar = QTabBar()
    bar.addTab("One")
    bar.addTab("Two")
    bar.setCurrentIndex(0)
    return bar


def _table() -> QTableWidget:
    table = QTableWidget(2, 3)
    table.setHorizontalHeaderLabels(["Name", "Value", "State"])
    for row in range(2):
        for column, value in enumerate((f"row {row + 1}", str(row * 10), "ok")):
            table.setItem(row, column, QTableWidgetItem(value))
    table.setMinimumHeight(110)
    return table


def _header() -> QWidget:
    # QHeaderView only exists inside a view, so show a small table: its header
    # is what QHeaderView::section rules style.
    holder = QWidget()
    layout = QVBoxLayout(holder)
    table = _table()
    table.setMinimumHeight(90)
    layout.addWidget(table)
    return holder


def _list() -> QListWidget:
    listing = QListWidget()
    listing.addItems(["First item", "Second item", "Third item"])
    listing.setCurrentRow(1)
    listing.setMinimumHeight(100)
    return listing


def _tree() -> QTreeWidget:
    tree = QTreeWidget()
    tree.setHeaderLabels(["Item", "Value"])
    for name in ("Alpha", "Beta"):
        tree.addTopLevelItem(QTreeWidgetItem([name, "value"]))
    tree.setMinimumHeight(100)
    return tree


def _scroll_area() -> QScrollArea:
    area = QScrollArea()
    area.setWidget(QLabel("Scrollable content"))
    area.setMinimumHeight(90)
    return area


def _group_box() -> QGroupBox:
    box = QGroupBox("Group title")
    layout = QVBoxLayout(box)
    layout.addWidget(QPushButton("Inside"))
    return box


def _splitter() -> QSplitter:
    splitter = QSplitter(Qt.Orientation.Horizontal)
    splitter.addWidget(QLabel("Left"))
    splitter.addWidget(QLabel("Right"))
    splitter.setMinimumHeight(70)
    return splitter


def _toolbar() -> QToolBar:
    toolbar = QToolBar()
    toolbar.addAction("Run")
    toolbar.addAction("Stop")
    return toolbar


def _menubar() -> QMenuBar:
    bar = QMenuBar()
    bar.addMenu("File")
    bar.addMenu("Edit")
    return bar


def _menu() -> QMenu:
    menu = QMenu("Menu")
    menu.addAction("First action")
    menu.addAction("Second action")
    return menu


def _statusbar() -> QStatusBar:
    bar = QStatusBar()
    bar.showMessage("Ready")
    return bar


def _dock() -> QDockWidget:
    dock = QDockWidget("Dock title")
    dock.setMinimumSize(160, 90)
    return dock


def _date_edit() -> QDateEdit:
    edit = QDateEdit()
    edit.setDate(QDate.currentDate())
    return edit


def _datetime_edit() -> QDateTimeEdit:
    edit = QDateTimeEdit()
    edit.setDateTime(QDate.currentDate().startOfDay())
    return edit


def _time_edit() -> QTimeEdit:
    return QTimeEdit()


def _tool_box() -> QToolBox:
    box = QToolBox()
    box.addItem(QLabel("First page"), "First")
    box.addItem(QLabel("Second page"), "Second")
    box.setMinimumHeight(110)
    return box


def _lcd() -> QLCDNumber:
    lcd = QLCDNumber()
    lcd.setSegmentStyle(QLCDNumber.SegmentStyle.Flat)
    lcd.display(1234)
    lcd.setMinimumHeight(60)
    return lcd


def _font_combo() -> QFontComboBox:
    return QFontComboBox()


def _key_sequence_edit() -> QKeySequenceEdit:
    return QKeySequenceEdit(QKeySequence("Ctrl+Shift+P"))


def _calendar() -> QCalendarWidget:
    calendar = QCalendarWidget()
    calendar.setMinimumHeight(120)
    return calendar


def _main_window() -> QMainWindow:
    window = QMainWindow()
    window.setCentralWidget(QLabel("Central widget"))
    window.setMinimumSize(220, 110)
    return window


def _container() -> QWidget:
    holder = QWidget()
    layout = QHBoxLayout(holder)
    layout.addWidget(QLabel("Left"))
    layout.addWidget(QPushButton("Right"))
    return holder


def _dialog_button_box() -> QDialogButtonBox:
    box = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
    )
    return box


def _message_box() -> QMessageBox:
    box = QMessageBox()
    box.setWindowFlags(Qt.WindowType.Widget)
    box.setIcon(QMessageBox.Icon.Information)
    box.setText("Sample message")
    box.setInformativeText("A short explanation under the text.")
    box.setStandardButtons(
        QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel
    )
    return box


def _scrollable(widget: QWidget, height: int = 200) -> QWidget:
    """Wrap a large dialog so its size cannot stretch the designer panel."""
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setWidget(widget)
    scroll.setMinimumHeight(height)
    return scroll


def _color_dialog() -> QWidget:
    dialog = QColorDialog()
    dialog.setOptions(QColorDialog.ColorDialogOption.DontUseNativeDialog)
    dialog.setWindowFlags(Qt.WindowType.Widget)
    return _scrollable(dialog)


def _file_dialog() -> QWidget:
    dialog = QFileDialog()
    dialog.setOptions(QFileDialog.Option.DontUseNativeDialog)
    dialog.setWindowFlags(Qt.WindowType.Widget)
    dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
    dialog.setNameFilter("Videos (*.mp4 *.mkv);;All files (*)")
    return _scrollable(dialog)


def _tool_tip() -> QWidget:
    """Qt paints tooltips in their own window; show a stand-in that carries one."""
    label = QLabel("Hover this sample to see the real QToolTip")
    label.setWordWrap(True)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setMinimumHeight(60)
    label.setToolTip("A tooltip styled by the theme")
    return label


_FACTORIES: dict[str, Callable[[], QWidget]] = {
    "QWidget": _container,
    "QDialog": _container,
    "QMainWindow": _main_window,
    "QFrame": _frame,
    "QLabel": _label,
    "QPushButton": _button,
    "QToolButton": _tool_button,
    "QCheckBox": _check_box,
    "QRadioButton": _radio_button,
    "QLineEdit": _line_edit,
    "QComboBox": _combo,
    "QSpinBox": _spin_box,
    "QDoubleSpinBox": _double_spin_box,
    "QSlider": _slider,
    "QDial": _dial,
    "QProgressBar": _progress,
    "QScrollBar": _scrollbar,
    "QTextEdit": _text_edit,
    "QTextBrowser": _text_browser,
    "QPlainTextEdit": _plain_text_edit,
    "QTabWidget": _tab_widget,
    "QTabBar": _tab_bar,
    "QTableWidget": _table,
    "QTableView": _table,
    "QHeaderView": _header,
    "QListWidget": _list,
    "QListView": _list,
    "QTreeWidget": _tree,
    "QTreeView": _tree,
    "QScrollArea": _scroll_area,
    "QAbstractScrollArea": _scroll_area,
    "QGroupBox": _group_box,
    "QSplitter": _splitter,
    "QToolBar": _toolbar,
    "QMenuBar": _menubar,
    "QMenu": _menu,
    "QStatusBar": _statusbar,
    "QDockWidget": _dock,
    "QDateEdit": _date_edit,
    "QDateTimeEdit": _datetime_edit,
    "QTimeEdit": _time_edit,
    "QCalendarWidget": _calendar,
    "QToolBox": _tool_box,
    "QLCDNumber": _lcd,
    "QFontComboBox": _font_combo,
    "QKeySequenceEdit": _key_sequence_edit,
    "QDialogButtonBox": _dialog_button_box,
    "QMessageBox": _message_box,
    "QFileDialog": _file_dialog,
    "QColorDialog": _color_dialog,
    "QToolTip": _tool_tip,
    # abstract bases used by some themes: show a concrete relative instead
    "QAbstractButton": _button,
    "QAbstractSpinBox": _spin_box,
    "QAbstractSlider": _slider,
    "QAbstractItemView": _list,
}

SUPPORTED_CLASSES = tuple(sorted(_FACTORIES))


def sample_widget(class_name: str) -> QWidget:
    """Build a sample widget for ``class_name``, or a placeholder label."""
    factory = _FACTORIES.get(class_name)
    if factory is None:
        placeholder = QLabel(f"{class_name} sample")
        placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        placeholder.setMinimumHeight(60)
        return placeholder
    return factory()
