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
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field as dataclass_field
from typing import Iterable, Mapping

from PySide6.QtCore import QPointF, QRect, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QCompleter,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from qss_theme_editor.components import sample_widget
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

_RGB_RE = re.compile(
    r"^rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*(?:,\s*([\d.]+%?)\s*)?\)$",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(r"^(-?\d+)\s*([a-z%]*)$", re.IGNORECASE)
_BOX_RE = re.compile(r"^-?\d+\s*[a-z%]*(?:\s+-?\d+\s*[a-z%]*){0,3}$", re.IGNORECASE)
_NUMBER_PART_RE = re.compile(r"(-?\d+)\s*([a-z%]*)", re.IGNORECASE)
_URL_RE = re.compile(r"^url\(\s*(['\"]?)([^)'\"]+)\1\s*\)$", re.IGNORECASE)

_GRADIENT_RE = re.compile(r"^qlineargradient\s*\((.*)\)$", re.IGNORECASE | re.DOTALL)
_GRADIENT_KEYS = ("x1", "y1", "x2", "y2")

CHOICES: dict[str, tuple[str, ...]] = {
    "border-style": ("solid", "dashed", "dotted", "double", "outset", "inset", "groove", "ridge", "none"),
    "font-style": ("normal", "italic", "oblique"),
    "font-weight": ("normal", "bold", "100", "200", "300", "400", "500", "600", "700", "800", "900"),
    "text-align": ("left", "right", "center", "justify"),
    "background-repeat": ("repeat", "repeat-x", "repeat-y", "no-repeat"),
}

BORDER_PROPERTIES = frozenset({"border", "border-top", "border-right", "border-bottom", "border-left"})
BORDER_STYLES = ("none", "hidden", "solid", "dashed", "dotted", "double", "groove", "ridge", "inset", "outset")

#: Which kinds of value each property accepts, in the order the type selector
#: shows them. A Qt "Brush" is a colour *or* a gradient (and ``none`` where the
#: property can be cleared), which is why one property is edited several ways.
KINDS: dict[str, tuple[str, ...]] = {
    "background": ("color", "gradient", "none"),
    "background-color": ("color", "gradient"),
    "background-image": ("icon", "none"),
    "alternate-background-color": ("color", "gradient"),
    "selection-background-color": ("color", "gradient"),
    "selection-color": ("color",),
    "color": ("color",),
    "border-color": ("color", "gradient"),
    "border-top-color": ("color", "gradient"),
    "border-right-color": ("color", "gradient"),
    "border-bottom-color": ("color", "gradient"),
    "border-left-color": ("color", "gradient"),
    "gridline-color": ("color", "gradient"),
    "outline-color": ("color",),
    "border": ("border",),
    "border-top": ("border",),
    "border-right": ("border",),
    "border-bottom": ("border",),
    "border-left": ("border",),
    "image": ("icon", "none"),
    "border-image": ("icon", "none"),
    "titlebar-close-icon": ("icon",),
    "titlebar-normal-icon": ("icon",),
    "padding": ("number", "box"),
    "margin": ("number", "box"),
    "border-width": ("number", "box"),
    "border-radius": ("number", "box"),
    "outline-radius": ("number", "box"),
    "spacing": ("number",),
    "width": ("number",),
    "height": ("number",),
    "min-width": ("number",),
    "min-height": ("number",),
    "max-width": ("number",),
    "max-height": ("number",),
    "font-size": ("number",),
    "line-height": ("number",),
    "padding-top": ("number",),
    "padding-right": ("number",),
    "padding-bottom": ("number",),
    "padding-left": ("number",),
    "margin-top": ("number",),
    "margin-right": ("number",),
    "margin-bottom": ("number",),
    "margin-left": ("number",),
    "border-top-width": ("number",),
    "border-right-width": ("number",),
    "border-bottom-width": ("number",),
    "border-left-width": ("number",),
    "border-top-left-radius": ("number",),
    "border-top-right-radius": ("number",),
    "border-bottom-left-radius": ("number",),
    "border-bottom-right-radius": ("number",),
    "font-weight": ("choice", "number"),
    "border-style": ("choice",),
    "font-style": ("choice",),
    "text-align": ("choice",),
    "background-repeat": ("choice",),
}

KIND_LABELS: dict[str, str] = {
    "color": "Colour",
    "gradient": "Gradient",
    "none": "None",
    "border": "Border",
    "number": "Number",
    "box": "Sides",
    "choice": "Keyword",
    "icon": "Image",
    "text": "Text",
}

URL_PROPERTIES = frozenset(
    {"image", "background-image", "border-image", "titlebar-close-icon", "titlebar-normal-icon"}
)

_WEIGHT_KEYWORDS = {400: "normal", 700: "bold"}


def parse_box(value: str) -> list[tuple[int, str]] | None:
    """One to four lengths (``0 8px 0 8px``) as ``(number, unit)`` pairs."""
    text = value.strip()
    if not text or _BOX_RE.match(text) is None:
        return None
    return [(int(number), unit.lower()) for number, unit in _NUMBER_PART_RE.findall(text)]


def _alpha_byte(text: str) -> int | None:
    """A QSS alpha as a 0-255 byte: ``128``, ``0.5`` or ``50%``."""
    text = text.strip()
    try:
        if text.endswith("%"):
            return round(max(0.0, min(1.0, float(text[:-1]) / 100)) * 255)
        number = float(text)
    except ValueError:
        return None
    # QSS alpha in rgba() is an integer 0-255; a decimal is a 0-1 fraction.
    if "." in text:
        return round(max(0.0, min(1.0, number)) * 255)
    return max(0, min(255, round(number)))


def infer_kind(prop: str, value: str) -> str:
    """The kind ``value`` currently has for ``prop`` (the selector's default)."""
    text = value.strip()
    if not text:
        return "text"
    if _URL_RE.match(text) and prop in URL_PROPERTIES:
        return "icon"
    if parse_gradient(text) is not None:
        return "gradient"
    if prop in BORDER_PROPERTIES and split_border(text) is not None:
        return "border"
    if text.lower() == "none":
        return "none"
    if parse_color(text) is not None:
        return "color"
    if _NUMBER_RE.match(text):
        return "number"
    if parse_box(text) is not None:
        return "box"
    if prop in CHOICES:
        return "choice"
    return "text"


def parse_color(value: str) -> QColor | None:
    """Parse ``#rgb``, ``#rrggbb``, ``#aarrggbb``, ``rgb()``/``rgba()`` or a name."""
    text = value.strip()
    if not text:
        return None
    match = _RGB_RE.match(text)
    if match:
        red, green, blue = (int(group) for group in match.groups()[:3])
        alpha = match.group(4)
        alpha_value = 255 if alpha is None else _alpha_byte(alpha)
        if alpha_value is None or not all(0 <= channel <= 255 for channel in (red, green, blue)):
            return None
        return QColor(red, green, blue, alpha_value)
    color = QColor(text)
    return color if color.isValid() else None


def format_color(color: QColor, template: str) -> str:
    """Render ``color`` in the notation ``template`` used (rgba, rgb or hex).

    QSS spells ``rgba()`` alpha as 0-255 (``rgba(0, 113, 255, 100)`` is 39%
    opaque), so the editor writes bytes there and hex or names elsewhere.
    """
    lowered = template.strip().lower()
    if lowered.startswith("rgba"):
        return f"rgba({color.red()}, {color.green()}, {color.blue()}, {color.alpha()})"
    if lowered.startswith("rgb("):
        return f"rgb({color.red()}, {color.green()}, {color.blue()})"
    if color.alpha() < 255:
        return f"#{color.alpha():02x}{color.red():02x}{color.green():02x}{color.blue():02x}"
    return f"#{color.red():02x}{color.green():02x}{color.blue():02x}"


def _split_tokens(text: str) -> list[str]:
    """Split on spaces, keeping a ``func(...)`` argument in one token."""
    tokens: list[str] = []
    current: list[str] = []
    depth = 0
    for char in text:
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        if char.isspace() and depth == 0:
            if current:
                tokens.append("".join(current))
                current = []
            continue
        current.append(char)
    if current:
        tokens.append("".join(current))
    return tokens


def split_border(value: str) -> tuple[str, str, str] | None:
    """Split a ``border`` shorthand into ``(width, style, color)`` parts.

    The colour may be a plain colour, an ``rgb()``/``rgba()`` call or a whole
    gradient: ``2px solid qlineargradient(...)`` is two controls plus an editor.
    Returns ``None`` for anything else (keywords such as ``none``, unknown
    tokens), so the caller falls back to a text field.
    """
    text = value.strip()
    if not text:
        return None
    width = style = color = ""
    leftovers: list[str] = []
    for token in _split_tokens(text):
        lowered = token.lower()
        if not style and lowered in BORDER_STYLES:
            style = lowered
        elif not width and _NUMBER_RE.match(token):
            width = token
        elif not color and (
            parse_color(token) is not None or parse_gradient(token) is not None
        ):
            color = token
        else:
            leftovers.append(token)
    if leftovers or not style or not (width or color):
        return None
    return width, style, color


class ColorField(QWidget):
    """A swatch that opens the colour picker: no text copy of what it holds."""

    changed = Signal()

    def __init__(self, value: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._template = value
        self._value = value
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.swatch = QPushButton()
        self.swatch.setFixedSize(64, 22)
        self.swatch.setCursor(Qt.CursorShape.PointingHandCursor)
        self.swatch.setToolTip("Pick a colour")
        self.swatch.clicked.connect(self._pick_color)
        layout.addWidget(self.swatch, 0)
        layout.addStretch(1)
        self._update_swatch()

    def value(self) -> str:
        return self._value

    def set_value(self, text: str) -> None:
        self._value = text
        self._template = text or self._template
        self._update_swatch()
        self.changed.emit()

    def _update_swatch(self) -> None:
        color = parse_color(self._value)
        if color is None:
            self.swatch.setStyleSheet(
                "QPushButton { background: #cccccc; border: 1px solid #888; }"
            )
            self.swatch.setToolTip(f"{self._value or 'no colour'} (not a colour value)")
            return
        self.swatch.setStyleSheet(
            "QPushButton { border: 1px solid #666; background: "
            f"rgba({color.red()}, {color.green()}, {color.blue()}, {color.alpha()}); }}"
        )
        self.swatch.setToolTip(f"{self._value} — click to pick a colour")

    def _pick_color(self) -> None:
        initial = parse_color(self._value) or QColor("#ffffff")
        chosen = QColorDialog.getColor(
            initial,
            self,
            "Pick a colour",
            QColorDialog.ColorDialogOption.ShowAlphaChannel,
        )
        if chosen.isValid():
            self._value = format_color(chosen, self._template or "#000000")
            self._update_swatch()
            self.changed.emit()


class BorderField(QWidget):
    """Width + style + colour controls for a ``border``-style shorthand."""

    changed = Signal()

    def __init__(self, value: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.width_box = QSpinBox()
        self.width_box.setRange(0, 64)
        self.width_box.setMaximumWidth(72)
        self.style_combo = QComboBox()
        self.style_combo.setMinimumWidth(88)
        self.style_combo.setEditable(True)
        self.style_combo.addItems(BORDER_STYLES)
        self.color_field = ColorField()
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(("Colour", "Gradient"))
        self.mode_combo.setToolTip("Edit the border colour as one colour or as a gradient")
        self.mode_combo.setMaximumWidth(102)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)
        row.addWidget(self.width_box, 1)
        row.addWidget(self.style_combo, 2)
        row.addWidget(self.color_field, 4)
        row.addWidget(self.mode_combo, 0)

        self._colour_mode = "colour"
        self.gradient = GradientField()
        self.gradient.setVisible(False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addLayout(row)
        layout.addWidget(self.gradient)

        self.set_value(value)
        self.width_box.valueChanged.connect(self.changed)
        self.style_combo.currentTextChanged.connect(self.changed)
        self.color_field.changed.connect(self.changed)
        self.gradient.changed.connect(self.changed)
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)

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
        self._set_colour(color)

    def value(self) -> str:
        parts: list[str] = []
        if self._has_width or self.width_box.value() > 0:
            parts.append(f"{self.width_box.value()}{self._width_suffix}")
        style = self.style_combo.currentText().strip()
        if style:
            parts.append(style)
        color = (
            self.gradient.value()
            if self._colour_mode == "gradient"
            else self.color_field.value()
        )
        if color:
            parts.append(color)
        return " ".join(parts) or "none"

    # -- colour / gradient ----------------------------------------------------

    @property
    def colour_mode(self) -> str:
        """``colour`` or ``gradient``: which control edits the colour part."""
        return self._colour_mode

    def _set_colour(self, text: str) -> None:
        """Show the colour part in the control that knows how to edit it."""
        is_gradient = parse_gradient(text) is not None
        self._colour_mode = "gradient" if is_gradient else "colour"
        self.mode_combo.blockSignals(True)
        self.mode_combo.setCurrentIndex(1 if is_gradient else 0)
        self.mode_combo.blockSignals(False)
        self.color_field.setVisible(not is_gradient)
        self.gradient.setVisible(is_gradient)
        if is_gradient:
            self.gradient.set_value(text)
        else:
            self.color_field.set_value(text)

    def _on_mode_changed(self, index: int) -> None:
        target = "gradient" if index == 1 else "colour"
        if target == self._colour_mode:
            return
        if target == "gradient":
            base = parse_color(self.color_field.value().strip()) or QColor("#808080")
            stop = _format_gradient_color(base, "rgba(0, 0, 0, 255)")
            text = (
                "qlineargradient(spread:pad, x1:0, y1:0, x2:0, y2:1, "
                f"stop:0 {stop}, stop:1 {stop})"
            )
        else:
            first = self.gradient.first_color()
            text = format_color(first, "#000000") if first is not None else ""
        self._set_colour(text)
        self.changed.emit()

    def focus_first(self) -> None:
        """Put the caret where the "Find" box expects it."""
        if self._colour_mode == "gradient":
            self.gradient.focus_first()
        else:
            self.color_field.swatch.setFocus()


def _split_arguments(text: str) -> list[str]:
    """Split a function's argument list on the commas outside nested parens."""
    parts: list[str] = []
    depth = 0
    current: list[str] = []
    for char in text:
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        if char == "," and depth == 0:
            parts.append("".join(current).strip())
            current = []
            continue
        current.append(char)
    tail = "".join(current).strip()
    if tail:
        parts.append(tail)
    return parts


def _format_number(value: float) -> str:
    """``0.50`` -> ``0.5``, ``1.00`` -> ``1``: the shortest readable coordinate."""
    return f"{value:.2f}".rstrip("0").rstrip(".") or "0"


def _format_gradient_color(color: QColor, template: str) -> str:
    """Write ``color`` the way ``template`` does, so the alpha keeps its scale."""
    lowered = template.strip().lower()
    if lowered.startswith("rgba"):
        return f"rgba({color.red()}, {color.green()}, {color.blue()}, {color.alpha()})"
    if lowered.startswith("rgb("):
        return f"rgb({color.red()}, {color.green()}, {color.blue()})"
    if color.alpha() < 255:
        return f"#{color.alpha():02x}{color.red():02x}{color.green():02x}{color.blue():02x}"
    return f"#{color.red():02x}{color.green():02x}{color.blue():02x}"


@dataclass
class GradientStop:
    """One ``stop: 0 rgba(...)``, keeping the notation the theme used."""

    position: float
    color: QColor
    text: str

    def render(self) -> str:
        """The stop colour, verbatim while it is unchanged."""
        if parse_color(self.text) == self.color:
            return self.text
        return _format_gradient_color(self.color, self.text)


@dataclass
class LinearGradient:
    """A parsed ``qlineargradient(...)``: direction, spread and colour stops."""

    coords: dict[str, float] = dataclass_field(
        default_factory=lambda: {"x1": 0.0, "y1": 0.0, "x2": 1.0, "y2": 0.0}
    )
    stops: list[GradientStop] = dataclass_field(default_factory=list)
    spread: str = "pad"
    #: which of ``spread``/``x1``/... the original value spelled out, so
    #: rendering an untouched gradient reproduces it byte for byte
    written: set[str] = dataclass_field(default_factory=set)

    @property
    def start(self) -> tuple[float, float]:
        return self.coords["x1"], self.coords["y1"]

    @property
    def end(self) -> tuple[float, float]:
        return self.coords["x2"], self.coords["y2"]


def parse_gradient(value: str) -> LinearGradient | None:
    """Parse a ``qlineargradient(...)`` value; ``None`` when it is not one."""
    match = _GRADIENT_RE.match(value.strip())
    if match is None:
        return None
    gradient = LinearGradient()
    for argument in _split_arguments(match.group(1)):
        key, _, raw = argument.partition(":")
        key = key.strip().lower()
        raw = raw.strip()
        if not key or not raw:
            return None
        if key == "spread":
            gradient.spread = raw.lower()
            gradient.written.add(key)
        elif key in _GRADIENT_KEYS:
            try:
                gradient.coords[key] = float(raw)
            except ValueError:
                return None
            gradient.written.add(key)
        elif key == "stop":
            position_text, _, colour_text = raw.partition(" ")
            colour = parse_color(colour_text.strip())
            try:
                position = float(position_text)
            except ValueError:
                return None
            if colour is None:
                return None
            gradient.stops.append(GradientStop(position, colour, colour_text.strip()))
        else:
            return None
    if len(gradient.stops) < 2:
        return None
    return gradient


def format_gradient(gradient: LinearGradient) -> str:
    """Render a gradient as QSS, leaving untouched parts exactly as written."""
    parts: list[str] = []
    if "spread" in gradient.written:
        parts.append(f"spread:{gradient.spread}")
    for key in _GRADIENT_KEYS:
        if key in gradient.written:
            parts.append(f"{key}:{_format_number(gradient.coords[key])}")
    for stop in gradient.stops:
        parts.append(f"stop:{_format_number(stop.position)} {stop.render()}")
    return f"qlineargradient({', '.join(parts)})"


def _gradient_brush(gradient: LinearGradient, rect: QRect) -> QBrush:
    """Map the gradient's 0..1 coordinates onto ``rect``."""
    linear = QLinearGradient(
        rect.left() + gradient.coords["x1"] * rect.width(),
        rect.top() + gradient.coords["y1"] * rect.height(),
        rect.left() + gradient.coords["x2"] * rect.width(),
        rect.top() + gradient.coords["y2"] * rect.height(),
    )
    for stop in gradient.stops:
        linear.setColorAt(max(0.0, min(1.0, stop.position)), stop.color)
    return QBrush(linear)


def _paint_checkerboard(painter: QPainter, rect: QRect, size: int = 6) -> None:
    """A light checkerboard, so a transparent stop is visible as transparent."""
    painter.save()
    painter.setClipRect(rect)
    painter.fillRect(rect, QColor("#cfcfcf"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#f4f4f4"))
    for row, top in enumerate(range(rect.top(), rect.bottom() + 1, size)):
        shift = size if row % 2 else 0
        for left in range(rect.left() + shift, rect.right() + 1, size * 2):
            painter.drawRect(QRect(left, top, size, size))
    painter.restore()


class GradientPreview(QWidget):
    """A strip painted with the gradient the field holds."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(26)
        self.setMinimumWidth(140)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._gradient: LinearGradient | None = None

    def set_gradient(self, gradient: LinearGradient | None) -> None:
        self._gradient = gradient
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt name
        painter = QPainter(self)
        painter.setClipRect(self.rect())
        rect = self.rect().adjusted(0, 0, -1, -1)
        _paint_checkerboard(painter, rect)
        if self._gradient is not None:
            painter.fillRect(rect, _gradient_brush(self._gradient, rect))
        painter.setPen(QColor("#666"))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(rect)


class GradientDirection(QWidget):
    """Square canvas showing the gradient with two draggable handles."""

    dragged = Signal(str, float, float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(74, 74)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Drag the handles to change the gradient direction")
        self._gradient: LinearGradient | None = None
        self._dragging: str | None = None

    def set_gradient(self, gradient: LinearGradient | None) -> None:
        self._gradient = gradient
        self.update()

    def _canvas(self) -> QRect:
        return self.rect().adjusted(6, 6, -6, -6)

    def _to_pixels(self, point: tuple[float, float]) -> QPointF:
        rect = self._canvas()
        return QPointF(
            rect.left() + point[0] * rect.width(),
            rect.top() + point[1] * rect.height(),
        )

    def _to_units(self, position: QPointF) -> tuple[float, float]:
        rect = self._canvas()
        x = (position.x() - rect.left()) / max(1, rect.width())
        y = (position.y() - rect.top()) / max(1, rect.height())
        return (
            round(max(0.0, min(1.0, x)) * 20) / 20,
            round(max(0.0, min(1.0, y)) * 20) / 20,
        )

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt name
        if self._gradient is None:
            return
        position = event.position()
        distances = {
            key: (self._to_pixels(point) - position).manhattanLength()
            for key, point in (("start", self._gradient.start), ("end", self._gradient.end))
        }
        nearest = min(distances, key=distances.get)
        if distances[nearest] <= 18:
            self._dragging = nearest
            self.setFocus()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt name
        if self._dragging is None:
            return
        x, y = self._to_units(event.position())
        self.dragged.emit(self._dragging, x, y)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt name
        self._dragging = None

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt name
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        canvas = self._canvas()
        _paint_checkerboard(painter, canvas)
        if self._gradient is not None:
            painter.fillRect(canvas, _gradient_brush(self._gradient, canvas))
            painter.setPen(QColor("#111"))
            painter.setBrush(QColor("#ffffff"))
            for point in (self._gradient.start, self._gradient.end):
                painter.drawEllipse(self._to_pixels(point), 3.5, 3.5)
        painter.setPen(QColor("#666"))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(canvas)


class GradientField(QWidget):
    """Visual editor for a ``qlineargradient(...)``: preview, direction, stops."""

    changed = Signal()
    MAX_STOPS = 8

    def __init__(self, value: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._gradient = parse_gradient(value)
        self._text = value
        self._updating = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.preview = GradientPreview()
        layout.addWidget(self.preview)

        middle = QHBoxLayout()
        middle.setContentsMargins(0, 0, 0, 0)
        middle.setSpacing(6)
        self.direction = GradientDirection()
        self.direction.dragged.connect(self._on_dragged)
        middle.addWidget(self.direction, 0, Qt.AlignmentFlag.AlignTop)

        column = QVBoxLayout()
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(3)
        self.spread_combo = QComboBox()
        self.spread_combo.setEditable(True)
        self.spread_combo.addItems(("pad", "repeat", "reflect"))
        self.spread_combo.setToolTip("spread: what the gradient does beyond its stops")
        self.spread_combo.setMaximumWidth(110)
        self.spread_combo.currentTextChanged.connect(self._on_spread_changed)
        column.addWidget(self.spread_combo, 0, Qt.AlignmentFlag.AlignLeft)

        self._stops_host = QWidget()
        self._stops_layout = QVBoxLayout(self._stops_host)
        self._stops_layout.setContentsMargins(0, 0, 0, 0)
        self._stops_layout.setSpacing(3)
        column.addWidget(self._stops_host)

        self.add_button = QPushButton("Add stop")
        self.add_button.setToolTip("Insert a stop halfway in the widest gap")
        self.add_button.clicked.connect(self.add_stop)
        column.addWidget(self.add_button, 0, Qt.AlignmentFlag.AlignLeft)
        column.addStretch(1)
        middle.addLayout(column, 1)
        layout.addLayout(middle)

        self._rebuild_stops()
        self._refresh()

    # -- value ----------------------------------------------------------------

    def value(self) -> str:
        if self._gradient is None:
            return self._text
        return format_gradient(self._gradient)

    def set_value(self, text: str) -> None:
        self._text = text
        gradient = parse_gradient(text)
        if gradient is not None:
            self._gradient = gradient
            self._rebuild_stops()
            self._refresh()

    def points(self) -> tuple[float, float, float, float]:
        if self._gradient is None:
            return (0.0, 0.0, 1.0, 0.0)
        return (
            self._gradient.coords["x1"],
            self._gradient.coords["y1"],
            self._gradient.coords["x2"],
            self._gradient.coords["y2"],
        )

    def stop_colors(self) -> list[QColor]:
        return [stop.color for stop in self._gradient.stops] if self._gradient else []

    def first_color(self) -> QColor | None:
        """The colour of the first stop, used when folding back to one colour."""
        if self._gradient is None or not self._gradient.stops:
            return None
        return self._gradient.stops[0].color

    # -- editing --------------------------------------------------------------

    def set_points(self, x1: float, y1: float, x2: float, y2: float) -> None:
        """Move both endpoints; they are written to the value from now on."""
        if self._gradient is None:
            return
        for key, number in zip(_GRADIENT_KEYS, (x1, y1, x2, y2)):
            self._gradient.coords[key] = round(max(0.0, min(1.0, number)), 2)
            self._gradient.written.add(key)
        self._refresh()
        self.changed.emit()

    def set_stop_color(self, index: int, color: QColor) -> None:
        if self._gradient is None or not 0 <= index < len(self._gradient.stops):
            return
        self._gradient.stops[index].color = color
        self._rebuild_stops()
        self._refresh()
        self.changed.emit()

    def set_stop_position(self, index: int, position: float) -> None:
        if self._gradient is None or not 0 <= index < len(self._gradient.stops):
            return
        self._gradient.stops[index].position = round(max(0.0, min(1.0, position)), 2)
        self._refresh()
        self.changed.emit()

    def add_stop(self) -> None:
        if self._gradient is None or len(self._gradient.stops) >= self.MAX_STOPS:
            return
        stops = sorted(self._gradient.stops, key=lambda stop: stop.position)
        gaps = [
            (stops[index + 1].position - stops[index].position, index)
            for index in range(len(stops) - 1)
        ]
        _width, index = max(gaps) if gaps else (0.0, 0)
        left = stops[index]
        right = stops[min(index + 1, len(stops) - 1)]
        color = QColor(
            (left.color.red() + right.color.red()) // 2,
            (left.color.green() + right.color.green()) // 2,
            (left.color.blue() + right.color.blue()) // 2,
            (left.color.alpha() + right.color.alpha()) // 2,
        )
        self._gradient.stops.append(
            GradientStop(
                round((left.position + right.position) / 2, 2),
                color,
                _format_gradient_color(color, left.text),
            )
        )
        self._gradient.stops.sort(key=lambda stop: stop.position)
        self._rebuild_stops()
        self._refresh()
        self.changed.emit()

    def remove_stop(self, index: int) -> None:
        if self._gradient is None or len(self._gradient.stops) <= 2:
            return
        if not 0 <= index < len(self._gradient.stops):
            return
        del self._gradient.stops[index]
        self._rebuild_stops()
        self._refresh()
        self.changed.emit()

    # -- internals ------------------------------------------------------------

    def _rebuild_stops(self) -> None:
        while self._stops_layout.count():
            item = self._stops_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        if self._gradient is None:
            self._stops_host.setVisible(False)
            self.direction.setEnabled(False)
            self.add_button.setEnabled(False)
            return
        self._stops_host.setVisible(True)
        self.direction.setEnabled(True)
        self.add_button.setEnabled(len(self._gradient.stops) < self.MAX_STOPS)
        removable = len(self._gradient.stops) > 2
        for index, stop in enumerate(self._gradient.stops):
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(4)

            position = QDoubleSpinBox()
            position.setRange(0.0, 1.0)
            position.setDecimals(2)
            position.setSingleStep(0.05)
            position.setValue(stop.position)
            position.setFixedWidth(72)
            position.setToolTip("Position of this stop, 0 at the start, 1 at the end")
            position.valueChanged.connect(
                lambda number, index=index: self._on_position_changed(index, number)
            )

            swatch = QPushButton()
            swatch.setFixedSize(22, 22)
            swatch.setToolTip("Pick this stop's colour")
            swatch.setStyleSheet(
                "border: 1px solid #666; background: "
                f"{stop.color.name(QColor.NameFormat.HexArgb)};"
            )
            swatch.clicked.connect(
                lambda _checked=False, index=index: self._pick_stop_color(index)
            )

            remove = QPushButton("\u2212")
            remove.setFixedSize(22, 22)
            remove.setEnabled(removable)
            remove.setToolTip("Remove this stop")
            remove.clicked.connect(
                lambda _checked=False, index=index: self.remove_stop(index)
            )

            row_layout.addWidget(position)
            row_layout.addWidget(swatch)
            row_layout.addStretch(1)
            row_layout.addWidget(remove)
            self._stops_layout.addWidget(row)

    def _refresh(self) -> None:
        self._updating = True
        try:
            self.preview.set_gradient(self._gradient)
            self.direction.set_gradient(self._gradient)
            if self._gradient is not None:
                self.spread_combo.setCurrentText(self._gradient.spread)
        finally:
            self._updating = False

    def _on_dragged(self, endpoint: str, x: float, y: float) -> None:
        if self._gradient is None:
            return
        keys = ("x1", "y1") if endpoint == "start" else ("x2", "y2")
        self._gradient.coords[keys[0]] = x
        self._gradient.coords[keys[1]] = y
        self._gradient.written.update(keys)
        self._refresh()
        self.changed.emit()

    def _on_spread_changed(self, text: str) -> None:
        if self._updating or self._gradient is None:
            return
        spread = text.strip().lower()
        if not spread:
            return
        self._gradient.spread = spread
        self._gradient.written.add("spread")
        self._refresh()
        self.changed.emit()

    def _on_position_changed(self, index: int, number: float) -> None:
        if self._updating or self._gradient is None:
            return
        self._gradient.stops[index].position = round(number, 2)
        self._refresh()
        self.changed.emit()

    def _pick_stop_color(self, index: int) -> None:
        if self._gradient is None:
            return
        chosen = QColorDialog.getColor(
            self._gradient.stops[index].color,
            self,
            "Pick a stop colour",
            QColorDialog.ColorDialogOption.ShowAlphaChannel,
        )
        if chosen.isValid():
            self.set_stop_color(index, chosen)

    def focus_first(self) -> None:
        """Put the caret on the gradient's direction canvas."""
        self.direction.setFocus()


class BoxField(QWidget):
    """Four spin boxes for a one-to-four value length shorthand.

    ``padding: 4px`` fills all four boxes with the same value; ``0 8px`` is
    expanded to top/bottom and left/right. Rendering collapses equal sides back
    to the shortest equivalent value, so untouched themes keep their notation.
    """

    changed = Signal()

    def __init__(self, value: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._suffixes = ["", "", "", ""]
        self.spins: list[QSpinBox] = []

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        for side in ("Top", "Right", "Bottom", "Left"):
            spin = QSpinBox()
            spin.setRange(-999, 999)
            spin.setMaximumWidth(64)
            spin.setToolTip(f"{side} length")
            self.spins.append(spin)
            layout.addWidget(spin)
        self.unit = QLabel()
        self.unit.setObjectName("boxUnit")
        layout.addWidget(self.unit, 0)
        layout.addStretch(1)

        self.set_value(value)
        for spin in self.spins:
            spin.valueChanged.connect(self._on_changed)

    def set_value(self, text: str) -> None:
        parts = parse_box(text) or [(0, "")]
        if len(parts) == 1:
            parts = parts * 4
        elif len(parts) == 2:
            vertical, horizontal = parts
            parts = [vertical, horizontal, vertical, horizontal]
        elif len(parts) == 3:
            top, horizontal, bottom = parts
            parts = [top, horizontal, bottom, horizontal]
        self._suffixes = [unit for _number, unit in parts]
        units = set(self._suffixes)
        self.unit.setText(self._suffixes[0] if len(units) == 1 else "")
        for spin, (number, _unit) in zip(self.spins, parts):
            spin.blockSignals(True)
            spin.setValue(int(number))
            spin.blockSignals(False)

    def value(self) -> str:
        top, right, bottom, left = (spin.value() for spin in self.spins)
        suffixes = self._suffixes
        if top == right == bottom == left:
            return f"{top}{suffixes[0]}"
        if top == bottom and right == left:
            return f"{top}{suffixes[0]} {right}{suffixes[1]}"
        return " ".join(
            f"{number}{suffix}"
            for number, suffix in zip((top, right, bottom, left), suffixes)
        )

    def _on_changed(self) -> None:
        self.changed.emit()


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
