"""Structured QSS designer: pick a component, edit its properties, commit.

Every widget class the theme styles gets a component entry with a live sample and
a form of controls: a colour swatch for colours, three controls (width, style,
colour) for ``border``-style shorthands, a spin box for lengths, a combo box for
enumerated keywords, an icon picker for ``image: url(...)`` and a plain field for
everything else. Edits stay pending until the user commits them, at which point
only the edited values are patched into the stylesheet text.
"""

from __future__ import annotations

import re
from typing import Iterable, Mapping

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QCompleter,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from qss_theme_editor.components import sample_widget
from qss_theme_editor.qss_doc import QssDocument, base_widget

__all__ = [
    "BorderField",
    "ColorField",
    "DesignerPanel",
    "PropertyField",
    "format_color",
    "parse_color",
    "split_border",
]

_RGB_RE = re.compile(
    r"^rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*(?:,\s*([\d.]+)\s*)?\)$",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(r"^(-?\d+)\s*(px)?$", re.IGNORECASE)
_URL_RE = re.compile(r"^url\(\s*(['\"]?)([^)'\"]+)\1\s*\)$", re.IGNORECASE)

CHOICES: dict[str, tuple[str, ...]] = {
    "border-style": ("solid", "dashed", "dotted", "double", "outset", "inset", "groove", "ridge", "none"),
    "font-style": ("normal", "italic", "oblique"),
    "font-weight": ("normal", "bold", "100", "200", "300", "400", "500", "600", "700", "800", "900"),
    "text-align": ("left", "right", "center", "justify"),
    "background-repeat": ("repeat", "repeat-x", "repeat-y", "no-repeat"),
}

BORDER_PROPERTIES = frozenset({"border", "border-top", "border-right", "border-bottom", "border-left"})
BORDER_STYLES = ("none", "hidden", "solid", "dashed", "dotted", "double", "groove", "ridge", "inset", "outset")


def parse_color(value: str) -> QColor | None:
    """Parse ``#rgb``, ``#rrggbb``, ``#aarrggbb``, ``rgb()``/``rgba()`` or a name."""
    text = value.strip()
    if not text:
        return None
    match = _RGB_RE.match(text)
    if match:
        red, green, blue = (int(group) for group in match.groups()[:3])
        alpha = match.group(4)
        alpha_value = 255 if alpha is None else max(0, min(255, round(float(alpha) * 255)))
        if not all(0 <= channel <= 255 for channel in (red, green, blue)):
            return None
        return QColor(red, green, blue, alpha_value)
    color = QColor(text)
    return color if color.isValid() else None


def format_color(color: QColor, template: str) -> str:
    """Render ``color`` in the notation ``template`` used (rgba, rgb or hex)."""
    lowered = template.strip().lower()
    if lowered.startswith("rgba"):
        alpha = f"{color.alpha() / 255:.2f}".rstrip("0").rstrip(".")
        return f"rgba({color.red()}, {color.green()}, {color.blue()}, {alpha})"
    if lowered.startswith("rgb("):
        return f"rgb({color.red()}, {color.green()}, {color.blue()})"
    if color.alpha() < 255:
        return f"#{color.alpha():02x}{color.red():02x}{color.green():02x}{color.blue():02x}"
    return f"#{color.red():02x}{color.green():02x}{color.blue():02x}"


def split_border(value: str) -> tuple[str, str, str] | None:
    """Split a ``border`` shorthand into ``(width, style, color)`` parts.

    Returns ``None`` when the value is not a plain shorthand (gradients, ``rgb()``
    with spaces, unknown keywords...), so the caller falls back to a text field.
    """
    text = value.strip()
    if not text or "(" in text:
        return None
    width = style = color = ""
    leftovers: list[str] = []
    for token in text.split():
        lowered = token.lower()
        if not style and lowered in BORDER_STYLES:
            style = lowered
        elif not width and _NUMBER_RE.match(token):
            width = token
        elif not color and parse_color(token) is not None:
            color = token
        else:
            leftovers.append(token)
    if leftovers or not style or not (width or color):
        return None
    return width, style, color


class ColorField(QWidget):
    """A swatch button plus a text field holding the colour value as written."""

    changed = Signal()

    def __init__(self, value: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._template = value
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.swatch = QPushButton()
        self.swatch.setFixedSize(24, 24)
        self.swatch.setToolTip("Pick a colour")
        self.swatch.clicked.connect(self._pick_color)

        self.line = QLineEdit(value)
        self.line.textChanged.connect(self._on_text_changed)

        layout.addWidget(self.swatch)
        layout.addWidget(self.line, 1)
        self._update_swatch()

    def value(self) -> str:
        return self.line.text().strip()

    def set_value(self, text: str) -> None:
        self.line.setText(text)
        self._update_swatch()

    def _on_text_changed(self) -> None:
        self._update_swatch()
        self.changed.emit()

    def _update_swatch(self) -> None:
        color = parse_color(self.value())
        if color is None:
            self.swatch.setStyleSheet("background: #cccccc; border: 1px solid #888;")
            self.swatch.setToolTip("Not a colour value")
            return
        self.swatch.setStyleSheet(
            "border: 1px solid #666; background: "
            f"rgba({color.red()}, {color.green()}, {color.blue()}, {color.alpha()});"
        )
        self.swatch.setToolTip(color.name())

    def _pick_color(self) -> None:
        initial = parse_color(self.value()) or QColor("#ffffff")
        chosen = QColorDialog.getColor(initial, self, "Pick a colour")
        if chosen.isValid():
            self.set_value(format_color(chosen, self._template or "#000000"))
            self.changed.emit()


class BorderField(QWidget):
    """Width + style + colour controls for a ``border``-style shorthand."""

    changed = Signal()

    def __init__(self, value: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        parts = split_border(value) or ("", "solid", "")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.width_box = QSpinBox()
        self.width_box.setRange(0, 64)
        self.width_box.setMaximumWidth(72)
        self.style_combo = QComboBox()
        self.style_combo.setMinimumWidth(88)
        self.style_combo.setEditable(True)
        self.style_combo.addItems(BORDER_STYLES)
        self.color_field = ColorField()

        layout.addWidget(self.width_box, 1)
        layout.addWidget(self.style_combo, 2)
        layout.addWidget(self.color_field, 4)

        self.set_value(value)
        self.width_box.valueChanged.connect(self.changed)
        self.style_combo.currentTextChanged.connect(self.changed)
        self.color_field.changed.connect(self.changed)

    # -- state ----------------------------------------------------------------

    def set_value(self, text: str) -> None:
        parts = split_border(text)
        width, style, color = parts if parts else ("", "solid", "")
        self._has_width = bool(width)
        self._width_suffix = "px" if self._has_width and width.lower().endswith("px") else ""
        self.width_box.setSuffix(" px" if self._width_suffix else "")
        digits = re.sub(r"[^0-9]", "", width or "") or "0"
        self.width_box.blockSignals(True)
        self.width_box.setValue(int(digits))
        self.width_box.blockSignals(False)
        self.style_combo.blockSignals(True)
        self.style_combo.setCurrentText(style)
        self.style_combo.blockSignals(False)
        self.color_field.set_value(color)

    def value(self) -> str:
        parts: list[str] = []
        if self._has_width or self.width_box.value() > 0:
            parts.append(f"{self.width_box.value()}{self._width_suffix}")
        style = self.style_combo.currentText().strip()
        if style:
            parts.append(style)
        color = self.color_field.value()
        if color:
            parts.append(color)
        return " ".join(parts) or "none"


class PropertyField(QWidget):
    """One editable QSS value, with a control suited to what it holds."""

    changed = Signal()

    def __init__(
        self,
        prop: str,
        value: str,
        icons: Iterable[str] = (),
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.property_name = prop
        self._template = value
        self._mode = "text"
        self._suffix = ""
        self.line: QLineEdit | None = None
        self.combo: QComboBox | None = None
        self.spin: QSpinBox | None = None
        self.color: ColorField | None = None
        self.border: BorderField | None = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        url_match = _URL_RE.match(value.strip())
        number_match = _NUMBER_RE.match(value.strip())
        border_parts = split_border(value) if prop in BORDER_PROPERTIES else None

        if url_match and prop == "image":
            self._mode = "icon"
            self.combo = QComboBox()
            icons = tuple(icons)
            for reference in icons:
                self.combo.addItem(reference, reference)
            current = url_match.group(2).strip()
            if current not in icons:
                self.combo.insertItem(0, current, current)
            self.combo.setCurrentIndex(max(0, self.combo.findData(current)))
            self.combo.currentIndexChanged.connect(self.changed)
            layout.addWidget(self.combo, 1)
        elif border_parts is not None:
            self._mode = "border"
            self.border = BorderField(value)
            self.border.changed.connect(self.changed)
            layout.addWidget(self.border, 1)
        elif parse_color(value) is not None:
            self._mode = "color"
            self.color = ColorField(value)
            self.color.changed.connect(self.changed)
            layout.addWidget(self.color, 1)
        elif number_match:
            self._mode = "number"
            self._suffix = " px" if number_match.group(2) else ""
            self.spin = QSpinBox()
            self.spin.setRange(-999, 999)
            self.spin.setSuffix(self._suffix)
            self.spin.setValue(int(number_match.group(1)))
            self.spin.valueChanged.connect(self.changed)
            layout.addWidget(self.spin, 1)
        elif prop in CHOICES:
            self._mode = "choice"
            self.combo = QComboBox()
            self.combo.setEditable(True)
            for option in CHOICES[prop]:
                self.combo.addItem(option)
            self.combo.setCurrentText(value)
            self.combo.currentTextChanged.connect(self.changed)
            layout.addWidget(self.combo, 1)
        else:
            self.line = QLineEdit(value)
            self.line.textChanged.connect(self.changed)
            layout.addWidget(self.line, 1)

    # -- value ----------------------------------------------------------------

    @property
    def mode(self) -> str:
        """Which control this field uses: icon, border, color, number, choice, text."""
        return self._mode

    def value(self) -> str:
        if self._mode == "icon" and self.combo is not None:
            reference = self.combo.currentData() or self.combo.currentText()
            return f"url({reference})"
        if self._mode == "border" and self.border is not None:
            return self.border.value()
        if self._mode == "color" and self.color is not None:
            return self.color.value()
        if self._mode == "number" and self.spin is not None:
            return f"{self.spin.value()}{self._suffix}"
        if self._mode == "choice" and self.combo is not None:
            return self.combo.currentText().strip()
        if self.line is not None:
            return self.line.text().strip()
        return ""

    def set_value(self, text: str) -> None:
        """Programmatically set the value (used by tests and resets)."""
        if self._mode == "icon" and self.combo is not None:
            match = _URL_RE.match(text.strip())
            reference = match.group(2).strip() if match else text
            index = self.combo.findData(reference)
            if index < 0:
                self.combo.insertItem(0, reference, reference)
                index = 0
            self.combo.setCurrentIndex(index)
        elif self._mode == "border" and self.border is not None:
            self.border.set_value(text)
        elif self._mode == "color" and self.color is not None:
            self.color.set_value(text)
        elif self._mode == "number" and self.spin is not None:
            match = _NUMBER_RE.match(text.strip())
            self.spin.setValue(int(match.group(1)) if match else 0)
        elif self._mode == "choice" and self.combo is not None:
            self.combo.setCurrentText(text)
        elif self.line is not None:
            self.line.setText(text)


class DesignerPanel(QWidget):
    """Component picker, sample preview and property form for one stylesheet."""

    pending_changed = Signal(int)
    commit_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.doc = QssDocument.parse("")
        self._icons: tuple[str, ...] = ()
        self._pending: dict[tuple[int, int], str] = {}
        self._fields: list[tuple[int, str, PropertyField]] = []
        self._qss = ""
        self._sample: QWidget | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        picker = QFormLayout()
        self.component_combo = QComboBox()
        self.component_combo.setObjectName("componentCombo")
        self.rule_combo = QComboBox()
        self.rule_combo.setObjectName("ruleCombo")
        self.rule_combo.setToolTip(
            "Each state is a separate rule: :hover, :pressed, :disabled, ::indicator…"
        )
        self.find_combo = QComboBox()
        self.find_combo.setObjectName("findCombo")
        self.find_combo.setEditable(True)
        self.find_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.find_combo.setToolTip(
            "Search every declaration in this stylesheet, including hover/pressed states"
        )
        completer = self.find_combo.completer()
        if completer is not None:
            completer.setFilterMode(Qt.MatchFlag.MatchContains)
            completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        find_line = self.find_combo.lineEdit()
        if find_line is not None:
            find_line.setPlaceholderText("Find a property, e.g. border-bottom-color")
            find_line.returnPressed.connect(self._on_find_text)
        picker.addRow("Component", self.component_combo)
        picker.addRow("Rule", self.rule_combo)
        picker.addRow("Find", self.find_combo)
        layout.addLayout(picker)

        self.sample_host = QFrame()
        self.sample_host.setObjectName("sampleHost")
        self.sample_host.setFrameShape(QFrame.Shape.StyledPanel)
        self.sample_host.setMinimumHeight(120)
        self._sample_layout = QVBoxLayout(self.sample_host)
        self._sample_layout.setContentsMargins(10, 10, 10, 10)
        layout.addWidget(QLabel("Component preview"))
        layout.addWidget(self.sample_host)

        self.form_scroll = QScrollArea()
        self.form_scroll.setObjectName("propertyScroll")
        self.form_scroll.setWidgetResizable(True)
        self._form_host = QWidget()
        self._form_layout = QFormLayout(self._form_host)
        self._form_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        # long property names (selection-background-color, border-bottom-color...)
        # go on their own line instead of squeezing the controls to nothing
        self._form_layout.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.form_scroll.setWidget(self._form_host)
        self.form_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(QLabel("Parameters"))
        layout.addWidget(self.form_scroll, 1)

        buttons = QHBoxLayout()
        self.commit_button = QPushButton("Commit changes")
        self.commit_button.setObjectName("commitButton")
        self.commit_button.setToolTip(
            "Write the pending values into the theme file on disk"
        )
        self.revert_button = QPushButton("Discard pending")
        buttons.addWidget(self.commit_button, 1)
        buttons.addWidget(self.revert_button)
        layout.addLayout(buttons)

        hint = QLabel(
            "Edits stay pending until you commit them; committing writes the theme "
            "file on disk."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.component_combo.currentTextChanged.connect(self._on_component_changed)
        self.rule_combo.currentIndexChanged.connect(self._on_rule_changed)
        self.find_combo.activated.connect(self._on_find_activated)
        self.commit_button.clicked.connect(self.commit_requested)
        self.revert_button.clicked.connect(self.clear_pending)
        self._sync_buttons()

    # -- loading --------------------------------------------------------------

    def load(self, doc: QssDocument, icon_refs: Iterable[str] = ()) -> None:
        """Fill the pickers from a parsed stylesheet."""
        self.doc = doc
        self._icons = tuple(icon_refs)
        self._pending.clear()

        selected = self.component_combo.currentText()
        groups = doc.components()
        self.component_combo.blockSignals(True)
        self.component_combo.clear()
        self.component_combo.addItems(sorted(groups))
        index = self.component_combo.findText(selected)
        self.component_combo.setCurrentIndex(index if index >= 0 else 0)
        self.component_combo.blockSignals(False)

        self._populate_finder()
        if self.component_combo.count():
            self._on_component_changed(self.component_combo.currentText())
        else:
            self._clear_form()
            self._clear_sample()
        self._sync_buttons()
        self.pending_changed.emit(0)

    def set_stylesheet(self, qss: str) -> None:
        """Style the component sample with the current stylesheet."""
        self._qss = qss
        if self._sample is not None:
            self._sample.setStyleSheet(qss)

    # -- pickers --------------------------------------------------------------

    def select_component(self, name: str) -> None:
        index = self.component_combo.findText(name)
        if index < 0:
            available = ", ".join(self.component_names())
            raise KeyError(f"component {name!r} not in this theme; available: {available}")
        self.component_combo.setCurrentIndex(index)

    def select_rule(self, selector: str) -> None:
        index = self.rule_combo.findText(selector)
        if index < 0:
            available = ", ".join(self.rule_selectors())
            raise KeyError(f"rule {selector!r} not found; available: {available}")
        self.rule_combo.setCurrentIndex(index)

    # -- search across every rule --------------------------------------------

    def find_property(self, needle: str) -> str | None:
        """Jump to the first declaration whose ``selector · property`` matches.

        Returns the selector it landed on, or ``None`` when nothing matched.
        """
        text = needle.strip().lower()
        if not text:
            return None
        for index in range(self.find_combo.count()):
            if text in self.find_combo.itemText(index).lower():
                rule_index, declaration_index = self.find_combo.itemData(index)
                return self.jump_to_declaration(rule_index, declaration_index)
        return None

    def jump_to_declaration(self, rule_index: int, declaration_index: int) -> str:
        """Show the rule owning a declaration and focus its control."""
        rule = self.doc.rules[rule_index]
        self.select_component(base_widget(rule.selector))
        self.select_rule(rule.selector)
        self._focus_declaration(declaration_index)
        return rule.selector

    def _populate_finder(self) -> None:
        self.find_combo.blockSignals(True)
        self.find_combo.clear()
        for rule_index, rule in enumerate(self.doc.rules):
            for declaration_index, declaration in enumerate(rule.declarations):
                label = f"{rule.selector} \u00b7 {declaration.property} = {declaration.value}"
                self.find_combo.addItem(label, (rule_index, declaration_index))
        self.find_combo.setCurrentIndex(-1)
        self.find_combo.setEditText("")
        self.find_combo.blockSignals(False)

    def _on_find_activated(self, index: int) -> None:
        data = self.find_combo.itemData(index)
        if isinstance(data, tuple) and len(data) == 2:
            self.jump_to_declaration(data[0], data[1])

    def _on_find_text(self) -> None:
        self.find_property(self.find_combo.currentText())

    def _focus_declaration(self, declaration_index: int) -> None:
        for index, _prop, field in self._fields:
            if index != declaration_index:
                continue
            self.form_scroll.ensureWidgetVisible(field)
            field.setFocus()
            if field.color is not None:
                field.color.line.setFocus()
                field.color.line.selectAll()
            elif field.line is not None:
                field.line.setFocus()
                field.line.selectAll()
            return

    def component_names(self) -> list[str]:
        return [self.component_combo.itemText(i) for i in range(self.component_combo.count())]

    def rule_selectors(self) -> list[str]:
        return [self.rule_combo.itemText(i) for i in range(self.rule_combo.count())]

    # -- fields ---------------------------------------------------------------

    def fields(self) -> dict[str, PropertyField]:
        """Property -> field for the rule currently shown."""
        return {prop: field for _index, prop, field in self._fields}

    def pending_changes(self) -> Mapping[tuple[int, int], str]:
        return dict(self._pending)

    @property
    def pending_count(self) -> int:
        return len(self._pending)

    def committed_text(self) -> str:
        """The stylesheet with every pending value written in."""
        return self.doc.apply_changes(self._pending)

    def clear_pending(self) -> None:
        self._pending.clear()
        self._on_rule_changed(self.rule_combo.currentIndex())
        self._sync_buttons()
        self.pending_changed.emit(0)

    # -- internals ------------------------------------------------------------

    def _on_component_changed(self, name: str) -> None:
        previous_rule = self.rule_combo.currentText()
        indexes = self.doc.components().get(name, [])
        self.rule_combo.blockSignals(True)
        self.rule_combo.clear()
        for rule_index in indexes:
            self.rule_combo.addItem(self.doc.rules[rule_index].selector, rule_index)
        restored = self.rule_combo.findText(previous_rule) if previous_rule else -1
        self.rule_combo.setCurrentIndex(restored if restored >= 0 else 0)
        self.rule_combo.blockSignals(False)
        self._rebuild_sample(name)
        if self.rule_combo.count():
            self._on_rule_changed(self.rule_combo.currentIndex())
        else:
            self._clear_form()

    def _on_rule_changed(self, index: int) -> None:
        if index < 0 or self.rule_combo.count() == 0:
            self._clear_form()
            return
        rule_index = self.rule_combo.itemData(index)
        if rule_index is None:
            self._clear_form()
            return
        rule = self.doc.rules[rule_index]

        self._clear_form()
        for declaration_index, declaration in enumerate(rule.declarations):
            key = (rule_index, declaration_index)
            value = self._pending.get(key, declaration.value)
            field = PropertyField(declaration.property, value, self._icons)
            field.changed.connect(
                lambda key=key, field=field: self._on_field_changed(key, field)
            )
            self._form_layout.addRow(declaration.property, field)
            self._fields.append((declaration_index, declaration.property, field))

    def _clear_form(self) -> None:
        while self._form_layout.count():
            item = self._form_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._fields = []

    def _rebuild_sample(self, name: str) -> None:
        self._clear_sample()
        sample = sample_widget(name)
        sample.setStyleSheet(self._qss)
        self._sample_layout.addWidget(sample)
        self._sample = sample

    def _clear_sample(self) -> None:
        while self._sample_layout.count():
            item = self._sample_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._sample = None

    def _on_field_changed(self, key: tuple[int, int], field: PropertyField) -> None:
        rule_index, declaration_index = key
        original = self.doc.rules[rule_index].declarations[declaration_index].value
        value = field.value()
        if value == original:
            self._pending.pop(key, None)
        else:
            self._pending[key] = value
        self._sync_buttons()
        self.pending_changed.emit(len(self._pending))

    def _sync_buttons(self) -> None:
        count = len(self._pending)
        self.commit_button.setEnabled(count > 0)
        self.revert_button.setEnabled(count > 0)
        self.commit_button.setText(
            f"Commit {count} change{'s' if count != 1 else ''}" if count else "Commit changes"
        )
