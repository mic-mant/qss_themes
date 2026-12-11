"""The component gallery the stylesheet under edit is applied to.

Every widget class a theme can style appears here in a card, grouped by what it
does in an interface: buttons, toggles, text, values, selectors, tabs,
containers, views, tables, date and time, window chrome, dialogs, file dialogs
and feedback. States that cannot be produced by interaction (disabled, checked,
partial, selected, busy) are laid out next to their normal variant, so a
screenshot of the gallery shows every rule at a glance; hover, pressed, focus
and open-menu rules appear as soon as the user interacts with the sample.
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QDate, QTime, Qt
from PySide6.QtGui import QFont, QKeySequence
from PySide6.QtWidgets import (
    QCalendarWidget,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDateEdit,
    QDateTimeEdit,
    QDial,
    QDialog,
    QDialogButtonBox,
    QDockWidget,
    QDoubleSpinBox,
    QFileDialog,
    QFontComboBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QKeySequenceEdit,
    QLabel,
    QLCDNumber,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QScrollBar,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabBar,
    QTabWidget,
    QTextBrowser,
    QTextEdit,
    QTimeEdit,
    QToolBox,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

__all__ = ["GALLERY_CLASSES", "PreviewPanel"]

#: Every class the gallery represents, used by the tests to keep the gallery in
#: sync with the classes the themes style. A few entries share a representative
#: widget because Qt's type selectors also match subclasses (QTableWidget is a
#: QTableView, a menu bar owns its QMenus, and so on).
GALLERY_CLASSES = frozenset(
    {
        "QCalendarWidget",
        "QCheckBox",
        "QColorDialog",
        "QComboBox",
        "QDateEdit",
        "QDateTimeEdit",
        "QDial",
        "QDialog",
        "QDialogButtonBox",
        "QDockWidget",
        "QDoubleSpinBox",
        "QFileDialog",
        "QFontComboBox",
        "QFrame",
        "QGroupBox",
        "QHeaderView",
        "QKeySequenceEdit",
        "QLCDNumber",
        "QLabel",
        "QLineEdit",
        "QListView",
        "QListWidget",
        "QMainWindow",
        "QMenu",
        "QMenuBar",
        "QMessageBox",
        "QPlainTextEdit",
        "QProgressBar",
        "QPushButton",
        "QRadioButton",
        "QScrollArea",
        "QScrollBar",
        "QSlider",
        "QSpinBox",
        "QSplitter",
        "QStatusBar",
        "QTabBar",
        "QTabWidget",
        "QTableView",
        "QTableWidget",
        "QTextBrowser",
        "QTextEdit",
        "QTimeEdit",
        "QToolBar",
        "QToolBox",
        "QToolButton",
        "QToolTip",
        "QTreeView",
        "QTreeWidget",
        "QWidget",
    }
)

COLUMN_BREAK = 700


@dataclass
class _Card:
    title: str
    widget: QWidget
    full_width: bool


def _small_font(widget: QWidget, delta: float = -0.5) -> None:
    font = widget.font()
    font.setPointSizeF(max(7.5, font.pointSizeF() + delta))
    widget.setFont(font)


def _bold(widget: QWidget) -> None:
    font = widget.font()
    font.setBold(True)
    widget.setFont(font)


def _secondary(widget: QWidget) -> None:
    _small_font(widget, -0.5)


def _scrollable(widget: QWidget, height: int) -> QScrollArea:
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setWidget(widget)
    scroll.setMinimumHeight(height)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    return scroll


def _table() -> QTableWidget:
    table = QTableWidget(4, 3)
    table.setHorizontalHeaderLabels(["Name", "Value", "State"])
    for row in range(4):
        for column, value in enumerate((f"row {row + 1}", str(row * 10), "ok")):
            table.setItem(row, column, QTableWidgetItem(value))
    table.setAlternatingRowColors(True)
    table.setCurrentCell(1, 1)
    table.setMinimumHeight(170)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    return table


def _list() -> QListWidget:
    listing = QListWidget()
    listing.addItems(["First item", "Second item", "Third item", "Fourth item"])
    listing.setAlternatingRowColors(True)
    listing.setCurrentRow(1)
    listing.setMinimumHeight(150)
    return listing


def _tree() -> QTreeWidget:
    tree = QTreeWidget()
    tree.setHeaderLabels(["Name", "Kind"])
    library = QTreeWidgetItem(["Library", "folder"])
    for name in ("Album one", "Album two"):
        library.addChild(QTreeWidgetItem([name, "folder"]))
    tree.addTopLevelItem(library)
    tree.expandAll()
    tree.setAlternatingRowColors(True)
    tree.setCurrentItem(library.child(0))
    tree.setMinimumHeight(150)
    return tree


def _mini_window() -> QMainWindow:
    window = QMainWindow()
    window.setMinimumSize(360, 220)

    file_menu = window.menuBar().addMenu("File")
    file_menu.addAction("Open…")
    file_menu.addAction("Save")
    window.menuBar().addMenu("Edit")

    toolbar = window.addToolBar("Main")
    toolbar.addAction("Open")
    toolbar.addAction("Analyze")
    undo = toolbar.addAction("Undo")
    undo.setEnabled(False)

    central = QWidget()
    central_layout = QVBoxLayout(central)
    central_layout.setContentsMargins(14, 12, 14, 12)
    central_layout.setSpacing(8)
    caption = QLabel("Central widget")
    central_layout.addWidget(caption)
    central_layout.addWidget(QLineEdit("Sample input"))
    central_layout.addWidget(QPushButton("Primary action"))
    central_layout.addStretch(1)
    window.setCentralWidget(central)

    dock = QDockWidget("Dock title")
    dock.setWidget(QLabel("Docked content"))
    window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)

    window.statusBar().showMessage("Status bar")
    return window


def _dialog() -> QDialog:
    dialog = QDialog()
    dialog.setWindowFlags(Qt.WindowType.Widget)
    dialog.setMinimumWidth(260)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(14, 12, 14, 12)
    layout.setSpacing(8)

    field = QLineEdit("Dialog field")
    layout.addWidget(field)
    toggle = QCheckBox("Remember this choice")
    toggle.setChecked(True)
    layout.addWidget(toggle)
    layout.addWidget(
        QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
    )
    return dialog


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


def _file_selector() -> QFileDialog:
    dialog = QFileDialog()
    dialog.setOptions(QFileDialog.Option.DontUseNativeDialog)
    dialog.setWindowFlags(Qt.WindowType.Widget)
    dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
    dialog.setNameFilter("Videos (*.mp4 *.mkv);;All files (*)")
    return dialog


def _color_picker() -> QColorDialog:
    dialog = QColorDialog()
    dialog.setOptions(QColorDialog.ColorDialogOption.DontUseNativeDialog)
    dialog.setWindowFlags(Qt.WindowType.Widget)
    return dialog


class PreviewPanel(QWidget):
    """A grouped gallery of representative widgets, styled as a whole.

    ``set_stylesheet`` applies the stylesheet to this widget and therefore to
    every child, which is what makes it a live preview of a theme.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("previewPanel")
        self.setMinimumWidth(640)

        #: class names represented by the gallery (see ``GALLERY_CLASSES``)
        self.covered_classes: set[str] = set()
        #: the widgets the cards display, in build order (used by the a11y tests)
        self._samples: list[QWidget] = []
        self._cards: list[_Card] = []
        self._columns = 0

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(12)

        heading = QLabel("Component gallery")
        _bold(heading)
        hint = QLabel(
            "Disabled, checked, partial, selected and busy states are shown next "
            "to the normal one. Hover, press, tab and open the menus to see the "
            ":hover, :pressed, :focus and menu rules."
        )
        hint.setWordWrap(True)
        _secondary(hint)
        outer.addWidget(heading)
        outer.addWidget(hint)

        self._grid_host = QWidget()
        self._grid = QGridLayout(self._grid_host)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(14)
        self._grid.setVerticalSpacing(14)
        outer.addWidget(self._grid_host)

        self._build_cards()
        self._relayout(2)

    # -- card construction ----------------------------------------------------

    def _card(
        self,
        title: str,
        note: str,
        rows: list[tuple[str, QWidget | list[QWidget]]],
        classes: set[str],
        *,
        full_width: bool = False,
    ) -> None:
        content = QWidget()
        rows_layout = QGridLayout(content)
        rows_layout.setContentsMargins(0, 0, 0, 0)
        rows_layout.setHorizontalSpacing(10)
        rows_layout.setVerticalSpacing(8)
        rows_layout.setColumnStretch(1, 1)

        for index, (caption, row_content) in enumerate(rows):
            label = QLabel(caption)
            label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            label.setMinimumWidth(104)
            label.setWordWrap(True)
            _secondary(label)
            rows_layout.addWidget(label, index, 0)
            if isinstance(row_content, QWidget):
                widgets = [row_content]
                rows_layout.addWidget(row_content, index, 1)
            else:
                widgets = list(row_content)
                holder = QWidget()
                row = QHBoxLayout(holder)
                row.setContentsMargins(0, 0, 0, 0)
                row.setSpacing(8)
                for widget in widgets:
                    row.addWidget(widget)
                row.addStretch(1)
                rows_layout.addWidget(holder, index, 1)
            self._samples.extend(widgets)
            # the caption is the sample's label: make it its buddy (no Alt mnemonic
            # here), so a screen reader announces what the sample stands for
            labelled = False
            for widget in widgets:
                if (
                    widget.focusPolicy() == Qt.FocusPolicy.NoFocus
                    or widget.accessibleName()
                ):
                    continue
                if not labelled:
                    label.setBuddy(widget)
                    labelled = True
                else:
                    # one label can buddy a single widget; name the rest after it
                    widget.setAccessibleName(caption)

        self._card_widget(
            title, note, content, classes, full_width=full_width
        )

    def _card_widget(
        self,
        title: str,
        note: str,
        content: QWidget,
        classes: set[str],
        *,
        full_width: bool = False,
    ) -> None:
        frame = QFrame()
        frame.setObjectName("previewCard")
        frame.setAccessibleName(title)
        if note:
            frame.setAccessibleDescription(note)
        frame.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 12, 14, 14)
        layout.setSpacing(8)

        heading = QLabel(title)
        _bold(heading)
        layout.addWidget(heading)
        if note:
            explanation = QLabel(note)
            explanation.setWordWrap(True)
            _secondary(explanation)
            layout.addWidget(explanation)

        # a horizontal holder makes wide content (table, mini window, dialogs)
        # fill the card instead of keeping its size hint
        content.setSizePolicy(
            QSizePolicy.Policy.Expanding, content.sizePolicy().verticalPolicy()
        )
        holder = QWidget()
        holder_layout = QHBoxLayout(holder)
        holder_layout.setContentsMargins(0, 0, 0, 0)
        holder_layout.addWidget(content, 1)
        layout.addWidget(holder)
        layout.addStretch(1)

        self.covered_classes.update(classes)
        self._cards.append(_Card(title, frame, full_width))

    # -- the gallery ----------------------------------------------------------

    def _build_cards(self) -> None:
        self._buttons_card()
        self._toggles_card()
        self._text_card()
        self._values_card()
        self._selectors_card()
        self._tabs_card()
        self._containers_card()
        self._feedback_card()
        self._collections_card()
        self._tables_card()
        self._datetime_card()
        self._window_card()
        self._dialogs_card()
        self._file_dialogs_card()

    def _buttons_card(self) -> None:
        disabled = QPushButton("Disabled")
        disabled.setEnabled(False)
        checked = QPushButton("Checkable")
        checked.setCheckable(True)
        checked.setChecked(True)

        tool = QToolButton(text="Tool")
        tool_disabled = QToolButton(text="Disabled")
        tool_disabled.setEnabled(False)
        tool_checked = QToolButton(text="Checked")
        tool_checked.setCheckable(True)
        tool_checked.setChecked(True)

        self._card(
            "Buttons",
            ":hover, :pressed and :checked on real buttons.",
            [
                ("Default", QPushButton("Default")),
                ("Disabled", disabled),
                ("Checked", checked),
                ("Tool button", [tool, tool_disabled, tool_checked]),
            ],
            {"QPushButton", "QToolButton"},
        )

    def _toggles_card(self) -> None:
        partial = QCheckBox("Partial")
        partial.setTristate(True)
        partial.setCheckState(Qt.CheckState.PartiallyChecked)
        disabled = QCheckBox("Disabled")
        disabled.setChecked(True)
        disabled.setEnabled(False)

        radio_disabled = QRadioButton("Disabled")
        radio_disabled.setChecked(True)
        radio_disabled.setEnabled(False)

        self._card(
            "Toggles",
            "Every indicator state, including partial.",
            [
                ("Checked", QCheckBox("Checked")),
                ("Unchecked", QCheckBox("Unchecked")),
                ("Partial", partial),
                ("Disabled", disabled),
                (
                    "Radios",
                    [
                        QRadioButton("Selected"),
                        QRadioButton("Option"),
                        radio_disabled,
                    ],
                ),
            ],
            {"QCheckBox", "QRadioButton"},
        )

    def _text_card(self) -> None:
        selected = QLineEdit("Selected text")
        selected.selectAll()
        disabled = QLineEdit("Disabled")
        disabled.setEnabled(False)
        placeholder = QLineEdit()
        placeholder.setPlaceholderText("Placeholder")

        plain = QPlainTextEdit()
        plain.setPlainText("Plain text\nsecond line")
        plain.setMinimumHeight(76)

        rich = QTextEdit()
        rich.setPlainText("Rich text content\nsecond line")
        rich.setMinimumHeight(76)

        browser = QTextBrowser()
        browser.setHtml("<p>Rich text <b>browser</b></p><p>Links and more</p>")
        browser.setMinimumHeight(76)

        self._card(
            "Text",
            "Focus a field for :focus and selection colours.",
            [
                ("Line edit", QLineEdit("Editable text")),
                ("Placeholder", placeholder),
                ("Selection", selected),
                ("Disabled", disabled),
                ("Plain text", plain),
                ("Rich text", rich),
                ("Browser", browser),
            ],
            {"QLineEdit", "QPlainTextEdit", "QTextEdit", "QTextBrowser"},
            full_width=False,
        )

    def _values_card(self) -> None:
        spin = QSpinBox()
        spin.setValue(42)
        double = QDoubleSpinBox()
        double.setValue(1.5)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setValue(60)
        dial = QDial()
        dial.setValue(30)
        scroll = QScrollBar(Qt.Orientation.Horizontal)
        scroll.setValue(40)
        lcd = QLCDNumber()
        lcd.setSegmentStyle(QLCDNumber.SegmentStyle.Flat)
        lcd.display(1234)
        lcd.setMinimumHeight(48)
        lcd.setMaximumWidth(150)
        dial.setMinimumSize(64, 64)

        self._card(
            "Values",
            "Groove, handle and sub-page rules.",
            [
                ("Spin box", spin),
                ("Double spin", double),
                ("Slider", slider),
                ("Dial", dial),
                ("Scroll bar", scroll),
                ("LCD", lcd),
            ],
            {"QSpinBox", "QDoubleSpinBox", "QSlider", "QDial", "QScrollBar", "QLCDNumber"},
        )

    def _selectors_card(self) -> None:
        combo = QComboBox()
        combo.addItems(["Alpha", "Beta", "Gamma"])
        combo.setCurrentIndex(1)
        disabled = QComboBox()
        disabled.addItems(["Disabled choice"])
        disabled.setEnabled(False)
        font = QFontComboBox()
        shortcut = QKeySequenceEdit(QKeySequence("Ctrl+Shift+P"))

        self._card(
            "Selectors",
            "Open the combo box for its item view.",
            [
                ("Combo box", combo),
                ("Disabled", disabled),
                ("Font", font),
                ("Shortcut", shortcut),
            ],
            {"QComboBox", "QFontComboBox", "QKeySequenceEdit"},
        )

    def _tabs_card(self) -> None:
        tabs = QTabWidget()
        for name in ("One", "Two", "Three"):
            page = QLabel(f"{name} content")
            page.setAlignment(Qt.AlignmentFlag.AlignCenter)
            tabs.addTab(page, name)
        tabs.setCurrentIndex(1)
        tabs.setMinimumHeight(120)

        bar = QTabBar()
        for name in ("One", "Two", "Three"):
            bar.addTab(name)
        bar.setCurrentIndex(1)

        self._card(
            "Tabs",
            "Selected, unselected and hovered tabs.",
            [("Tab widget", tabs), ("Tab bar", bar)],
            {"QTabWidget", "QTabBar"},
        )

    def _containers_card(self) -> None:
        group = QGroupBox("Group title")
        group_layout = QVBoxLayout(group)
        group_layout.addWidget(QPushButton("Inside"))

        toolbox = QToolBox()
        toolbox.addItem(QLabel("First page"), "First")
        toolbox.addItem(QLabel("Second page"), "Second")
        toolbox.setMinimumHeight(110)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(QLabel("Left"))
        splitter.addWidget(QLabel("Right"))
        splitter.setMinimumHeight(64)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(6, 4, 6, 4)
        page_layout.addWidget(
            QLabel("\n".join(f"Line {number}" for number in range(1, 15)))
        )
        page_layout.addStretch(1)
        scroll.setWidget(page)
        scroll.setMinimumHeight(90)

        frame = QFrame()
        frame.setFrameShape(QFrame.Shape.StyledPanel)
        frame_layout = QVBoxLayout(frame)
        frame_layout.addWidget(QLabel("Frame content"))

        self._card(
            "Containers",
            "Group titles, handles and scroll areas.",
            [
                ("Group box", group),
                ("Tool box", toolbox),
                ("Splitter", splitter),
                ("Scroll area", scroll),
                ("Frame", frame),
            ],
            {"QGroupBox", "QToolBox", "QSplitter", "QScrollArea", "QFrame", "QWidget"},
        )

    def _feedback_card(self) -> None:
        progress = QProgressBar()
        progress.setValue(65)
        progress.setFormat("%p%")
        busy = QProgressBar()
        busy.setRange(0, 0)
        busy.setFormat("")

        label = QLabel("Sample label")
        tooltip = QLabel("Hover this sample: the theme styles the real tooltip window")
        tooltip.setWordWrap(True)
        tooltip.setToolTip("A tooltip styled by the theme")

        self._card(
            "Feedback",
            "Determinate and busy chunk rules, plus a tooltip.",
            [
                ("Progress", progress),
                ("Busy", busy),
                ("Label", label),
                ("Tooltip", tooltip),
            ],
            {"QProgressBar", "QLabel", "QToolTip"},
        )

    def _collections_card(self) -> None:
        holder = QWidget()
        layout = QHBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(_list())
        layout.addWidget(_tree())

        self._card_widget(
            "Collections",
            "Alternating rows, selected items, expanded branch and headers.",
            holder,
            {"QListWidget", "QListView", "QTreeWidget", "QTreeView", "QHeaderView"},
            full_width=True,
        )

    def _tables_card(self) -> None:
        self._card_widget(
            "Tables",
            "Header sections, alternating rows, selected cell.",
            _table(),
            {"QTableWidget", "QTableView", "QHeaderView"},
            full_width=True,
        )

    def _datetime_card(self) -> None:
        date = QDateEdit()
        date.setDate(QDate.currentDate())
        time = QTimeEdit()
        time.setTime(QTime.currentTime())
        stamp = QDateTimeEdit()
        stamp.setDateTime(QDate.currentDate().startOfDay())

        calendar = QCalendarWidget()
        calendar.setMinimumHeight(170)

        self._card(
            "Date & time",
            "Calendar navigation bar and its view.",
            [
                ("Editors", [date, time, stamp]),
                ("Calendar", calendar),
            ],
            {"QDateEdit", "QTimeEdit", "QDateTimeEdit", "QCalendarWidget"},
            full_width=True,
        )

    def _window_card(self) -> None:
        self._card_widget(
            "Window",
            "Open File for the menu rules; the dock shows its title.",
            _mini_window(),
            {
                "QMainWindow",
                "QMenuBar",
                "QMenu",
                "QToolBar",
                "QToolButton",
                "QDockWidget",
                "QStatusBar",
            },
            full_width=True,
        )

    def _dialogs_card(self) -> None:
        holder = QWidget()
        layout = QHBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(_dialog(), 1)
        layout.addWidget(_message_box(), 1)

        self._card_widget(
            "Dialogs",
            "Dialog body, message box and their button boxes.",
            holder,
            {"QDialog", "QMessageBox", "QDialogButtonBox"},
            full_width=True,
        )

    def _file_dialogs_card(self) -> None:
        holder = QWidget()
        layout = QHBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(_scrollable(_file_selector(), 260), 1)
        layout.addWidget(_scrollable(_color_picker(), 260), 1)

        self._card_widget(
            "File & colour dialogs",
            "Non-native dialogs, so the theme applies.",
            holder,
            {"QFileDialog", "QColorDialog"},
            full_width=True,
        )

    # -- layout ---------------------------------------------------------------

    def _relayout(self, columns: int) -> None:
        """Place the cards in ``columns`` columns, letting wide cards span all."""
        if columns == self._columns:
            return
        self._columns = columns
        for card in self._cards:
            self._grid.removeWidget(card.widget)

        row = column = 0
        for card in self._cards:
            span = columns if card.full_width else 1
            if column + span > columns:
                row += 1
                column = 0
            self._grid.addWidget(card.widget, row, column, 1, span)
            column += span
            if column >= columns:
                row += 1
                column = 0

        for index in range(max(columns, 1)):
            self._grid.setColumnStretch(index, 1)
        for index in range(columns, 3):
            self._grid.setColumnStretch(index, 0)

    def resizeEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        super().resizeEvent(event)
        self._relayout(2 if self.width() >= COLUMN_BREAK else 1)

    # -- api ------------------------------------------------------------------

    def set_stylesheet(self, qss: str) -> None:
        """Apply ``qss`` to the preview (and all its children)."""
        self.setStyleSheet(qss)
