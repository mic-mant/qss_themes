"""Structured QSS designer: pick a component, edit its properties, commit.

Every widget class the theme styles gets a component entry with a live sample and
a form of controls: a type selector listing the kinds the property accepts
(colour, gradient, ``none``, a length, four sides, a keyword, an icon) over the
editor for that kind, a colour swatch for colours, three controls (width, style,
colour) for ``border``-style shorthands, and a gradient editor (live preview, two
draggable direction handles, a colour stop per row) for ``qlineargradient(...)``.
Edits stay pending until the user commits them; the app re-applies the pending
text to both previews on every change, and a commit patches only the edited
values into the stylesheet text and saves the theme file.

The value kinds live in :mod:`qss_theme_editor.designer_values` and the controls
in :mod:`qss_theme_editor.designer_fields`; this module wires them into
:class:`PropertyField` and :class:`DesignerPanel` and re-exports the public
names, so ``from qss_theme_editor.designer import ...`` keeps working.
"""

from __future__ import annotations

from typing import Iterable, Mapping

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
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
from qss_theme_editor.designer_fields import (
    BorderField,
    BoxField,
    ColorField,
    GradientDirection,
    GradientField,
    GradientPreview,
)
from qss_theme_editor.designer_values import (
    CHOICES,
    KINDS,
    KIND_LABELS,
    _NUMBER_RE,
    _URL_RE,
    _WEIGHT_KEYWORDS,
    GradientStop,
    LinearGradient,
    _format_gradient_color,
    format_color,
    format_gradient,
    infer_kind,
    parse_box,
    parse_color,
    parse_gradient,
    split_border,
)
from qss_theme_editor.qss_doc import QssDocument, base_widget

__all__ = [
    "BorderField",
    "BoxField",
    "ColorField",
    "DesignerPanel",
    "GradientDirection",
    "GradientField",
    "GradientPreview",
    "GradientStop",
    "KINDS",
    "KIND_LABELS",
    "LinearGradient",
    "PropertyField",
    "format_color",
    "format_gradient",
    "infer_kind",
    "parse_box",
    "parse_color",
    "parse_gradient",
    "split_border",
]

class PropertyField(QWidget):
    """One QSS value: a type selector plus the control that kind needs.

    The selector lists only the kinds the property accepts (``KINDS``) and
    starts on the kind the value already has, so opening a theme never rewrites
    its notation. Picking another kind rewrites the value into that notation and
    swaps the editor; the text of each kind is remembered, so switching back
    restores it instead of an approximation.
    """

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
        self._icons = tuple(icons)
        self._stash: dict[str, str] = {}
        self._suffix = ""
        self._none_text = "none"
        self._kind = infer_kind(prop, value)
        kinds = KINDS.get(prop) or ()
        if self._kind not in kinds:
            kinds = kinds + (self._kind,)
        self._kinds = kinds

        self.line: QLineEdit | None = None
        self.combo: QComboBox | None = None
        self.spin: QSpinBox | None = None
        self.color: ColorField | None = None
        self.border: BorderField | None = None
        self.gradient: GradientField | None = None
        self.box: BoxField | None = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.kind_combo = QComboBox()
        self.kind_combo.setObjectName("kindCombo")
        self.kind_combo.setToolTip("The kind of value this property holds here")
        self.kind_combo.setAccessibleName(f"{prop} kind")
        self.kind_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.kind_combo.setMaximumWidth(130)
        for kind in self._kinds:
            self.kind_combo.addItem(KIND_LABELS.get(kind, kind), kind)
        self.kind_combo.setCurrentIndex(max(0, self.kind_combo.findData(self._kind)))
        self.kind_combo.setVisible(len(self._kinds) > 1)
        layout.addWidget(self.kind_combo, 0)

        self._host = QWidget()
        self._host_layout = QHBoxLayout(self._host)
        self._host_layout.setContentsMargins(0, 0, 0, 0)
        self._host_layout.setSpacing(4)
        layout.addWidget(self._host, 1)

        self._show_editor(self._kind, value)
        self._stash[self._kind] = value
        self.kind_combo.currentIndexChanged.connect(self._on_kind_changed)

    # -- type -----------------------------------------------------------------

    @property
    def mode(self) -> str:
        """The editor in use: colour, gradient, border, box, number, choice, icon…"""
        return self._kind

    @property
    def kind(self) -> str:
        return self._kind

    @property
    def kinds(self) -> tuple[str, ...]:
        """Every kind this property can be edited as."""
        return self._kinds

    def _show_editor(self, kind: str, text: str) -> None:
        """Replace the inner editor with the widget ``kind`` needs."""
        while self._host_layout.count():
            item = self._host_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self.line = self.combo = self.spin = None
        self.color = self.border = self.gradient = self.box = None
        self._kind = kind
        self._suffix = ""

        if kind == "color":
            self.color = ColorField(text)
            editor: QWidget = self.color
        elif kind == "gradient":
            self.gradient = GradientField(text)
            editor = self.gradient
        elif kind == "border":
            self.border = BorderField(text)
            editor = self.border
        elif kind == "box":
            self.box = BoxField(text)
            editor = self.box
        elif kind == "number":
            match = _NUMBER_RE.match(text.strip())
            self._suffix = (match.group(2) or "") if match else ""
            self.spin = QSpinBox()
            self.spin.setRange(-999, 999)
            self.spin.setSuffix(f" {self._suffix}" if self._suffix else "")
            self.spin.setValue(int(match.group(1)) if match else 0)
            editor = self.spin
        elif kind == "choice":
            self.combo = QComboBox()
            self.combo.setEditable(True)
            for option in CHOICES.get(self.property_name, ()):
                self.combo.addItem(option)
            self.combo.setCurrentText(text)
            editor = self.combo
        elif kind == "icon":
            match = _URL_RE.match(text.strip())
            if self._icons:
                self.combo = QComboBox()
                for reference in self._icons:
                    self.combo.addItem(reference, reference)
                current = match.group(2).strip() if match else text.strip()
                if current not in self._icons:
                    self.combo.insertItem(0, current, current)
                self.combo.setCurrentIndex(max(0, self.combo.findData(current)))
                editor = self.combo
            else:
                self.line = QLineEdit(text)
                editor = self.line
        elif kind == "none":
            self._none_text = "none"
            label = QLabel(self._none_text)
            label.setObjectName("noneValue")
            label.setToolTip("Cleared: this property paints nothing")
            editor = label
        else:
            self.line = QLineEdit(text)
            editor = self.line

        self._editor = editor
        if not editor.accessibleName():
            editor.setAccessibleName(self.property_name)
        self._host_layout.addWidget(editor, 1)
        if isinstance(editor, (ColorField, GradientField, BorderField, BoxField)):
            editor.changed.connect(self._on_edited)
        elif isinstance(editor, QComboBox):
            if kind == "icon":
                editor.currentIndexChanged.connect(self._on_edited)
            else:
                editor.currentTextChanged.connect(self._on_edited)
        elif isinstance(editor, QSpinBox):
            editor.valueChanged.connect(self._on_edited)
        elif isinstance(editor, QLineEdit):
            editor.textChanged.connect(self._on_edited)

    def _on_kind_changed(self, index: int) -> None:
        if index < 0:
            return
        kind = self.kind_combo.itemData(index)
        if kind == self._kind:
            return
        current = self.value()
        self._stash[self._kind] = current
        text = self._stash.get(kind)
        if text is None:
            text = self.convert(kind, current)
            self._stash[kind] = text
        self._show_editor(kind, text)
        self._on_edited()

    # -- conversion -----------------------------------------------------------

    def convert(self, kind: str, current: str) -> str:
        """``current`` rewritten in ``kind``'s notation, as far as it makes sense."""
        current = current.strip()
        if kind == "color":
            gradient = parse_gradient(current)
            if gradient is not None and gradient.stops:
                return format_color(gradient.stops[0].color, "#000000")
            color = parse_color(current)
            return format_color(color, "#000000") if color is not None else "#000000"
        if kind == "gradient":
            color = parse_color(current) or QColor("#808080")
            stop = _format_gradient_color(color, "rgba(0, 0, 0, 255)")
            return (
                "qlineargradient(spread:pad, x1:0, y1:0, x2:0, y2:1, "
                f"stop:0 {stop}, stop:1 {stop})"
            )
        if kind == "none":
            return "none"
        if kind == "number":
            if self.property_name == "font-weight":
                for number, keyword in _WEIGHT_KEYWORDS.items():
                    if current.lower() == keyword:
                        return str(number)
            parts = parse_box(current)
            if parts:
                number, unit = parts[0]
                return f"{number}{unit}"
            match = _NUMBER_RE.match(current)
            return f"{match.group(1)}{match.group(2) or ''}" if match else "0"
        if kind == "box":
            return current if parse_box(current) is not None else "0"
        if kind == "choice":
            match = _NUMBER_RE.match(current)
            if match is not None and self.property_name == "font-weight":
                number = int(match.group(1))
                return _WEIGHT_KEYWORDS.get(number, str(number))
            options = CHOICES.get(self.property_name) or (current,)
            return current if current in options else options[0]
        if kind == "icon":
            icons = [ref for ref in self._icons if str(ref).lower().endswith(".svg")]
            return f"url({icons[0]})" if icons else "none"
        if kind == "border":
            color = current if parse_color(current) is not None else "#000000"
            return f"1px solid {color}"
        return current

    # -- value ----------------------------------------------------------------

    def value(self) -> str:
        if self._kind == "icon" and self.combo is not None:
            reference = self.combo.currentData() or self.combo.currentText()
            return f"url({reference})"
        if self._kind == "gradient" and self.gradient is not None:
            return self.gradient.value()
        if self._kind == "border" and self.border is not None:
            return self.border.value()
        if self._kind == "color" and self.color is not None:
            return self.color.value()
        if self._kind == "box" and self.box is not None:
            return self.box.value()
        if self._kind == "number" and self.spin is not None:
            return f"{self.spin.value()}{self._suffix}"
        if self._kind == "choice" and self.combo is not None:
            return self.combo.currentText().strip()
        if self._kind == "none":
            return self._none_text
        if self.line is not None:
            return self.line.text().strip()
        return ""

    def set_value(self, text: str) -> None:
        """Load ``text``, switching to the kind it belongs to (emits changed)."""
        kind = infer_kind(self.property_name, text)
        if kind not in self._kinds:
            kind = self._kind
        self._show_editor(kind, text)
        self.kind_combo.blockSignals(True)
        self.kind_combo.setCurrentIndex(max(0, self.kind_combo.findData(kind)))
        self.kind_combo.blockSignals(False)
        self._stash[kind] = text
        self.changed.emit()

    def _on_edited(self) -> None:
        self._stash[self._kind] = self.value()
        self.changed.emit()

    def focus_editor(self) -> None:
        """Focus the control that edits the current kind."""
        if self.color is not None:
            self.color.swatch.setFocus()
        elif self.gradient is not None:
            self.gradient.focus_first()
        elif self.border is not None:
            self.border.focus_first()
        elif self.box is not None:
            self.box.spins[0].setFocus()
        elif self.spin is not None:
            self.spin.setFocus()
        elif self.combo is not None:
            self.combo.setFocus()
        elif self.line is not None:
            self.line.setFocus()
            self.line.selectAll()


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
        self.component_combo.setAccessibleName("Component")
        self.rule_combo = QComboBox()
        self.rule_combo.setObjectName("ruleCombo")
        self.rule_combo.setAccessibleName("Rule")
        self.rule_combo.setToolTip(
            "Each state is a separate rule: :hover, :pressed, :disabled, ::indicator…"
        )
        self.find_combo = QComboBox()
        self.find_combo.setObjectName("findCombo")
        self.find_combo.setAccessibleName("Find property")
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
        self.sample_host.setAccessibleName("Component preview")
        self.sample_host.setAccessibleDescription(
            "Live sample of the selected component, styled with the current stylesheet"
        )
        self.sample_host.setFrameShape(QFrame.Shape.StyledPanel)
        self.sample_host.setMinimumHeight(120)
        self._sample_layout = QVBoxLayout(self.sample_host)
        self._sample_layout.setContentsMargins(10, 10, 10, 10)
        layout.addWidget(QLabel("Component preview"))
        layout.addWidget(self.sample_host)

        self.form_scroll = QScrollArea()
        self.form_scroll.setObjectName("propertyScroll")
        self.form_scroll.setAccessibleName("Property controls")
        self.form_scroll.setAccessibleDescription(
            "Scrollable controls for every property of the selected rule"
        )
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
            "The previews follow your edits as you make them; Commit writes them "
            "into the theme file on disk."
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

    @property
    def sample_qss(self) -> str:
        """The stylesheet the component sample is wearing (pending values included)."""
        return self._qss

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
            field.focus_editor()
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
        self.sample_host.setAccessibleName(f"{name} sample")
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
