"""Structured QSS designer: pick a component, edit its properties, commit.

Every widget class the theme styles gets a component entry with a live sample and
a form of controls: a colour swatch for colours, three controls (width, style,
colour) for ``border``-style shorthands, a gradient editor (live preview, two
draggable direction handles, a colour stop per row) for ``qlineargradient(...)``,
a spin box for lengths, a combo box for enumerated keywords, an icon picker for
``image: url(...)`` and a plain field for everything else. Edits stay pending until
the user commits them; the app re-applies the pending text to both previews on
every change, and a commit patches only the edited values into the stylesheet
text and saves the theme file.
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
    "ColorField",
    "DesignerPanel",
    "GradientDirection",
    "GradientField",
    "GradientPreview",
    "GradientStop",
    "LinearGradient",
    "PropertyField",
    "format_color",
    "format_gradient",
    "parse_color",
    "parse_gradient",
    "split_border",
]

_RGB_RE = re.compile(
    r"^rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*(?:,\s*([\d.]+)\s*)?\)$",
    re.IGNORECASE,
)
_NUMBER_RE = re.compile(r"^(-?\d+)\s*(px)?$", re.IGNORECASE)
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
            self.gradient.raw.setFocus()
            self.gradient.raw.selectAll()
        else:
            self.color_field.line.setFocus()
            self.color_field.line.selectAll()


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

        self.raw = QLineEdit(value)
        self.raw.setToolTip(
            "The value as written; edit it and press Enter to reload the controls"
        )
        self.raw.editingFinished.connect(self._on_raw_edited)
        layout.addWidget(self.raw)

        self._rebuild_stops()
        self._refresh()

    # -- value ----------------------------------------------------------------

    def value(self) -> str:
        if self._gradient is None:
            return self.raw.text().strip()
        return format_gradient(self._gradient)

    def set_value(self, text: str) -> None:
        self.raw.setText(text)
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
            self.raw.setText(self.value())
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

    def _on_raw_edited(self) -> None:
        if self._updating:
            return
        text = self.raw.text().strip()
        if not text:
            return
        gradient = parse_gradient(text)
        if gradient is None:
            self.raw.setToolTip("Not a linear gradient; the value is kept as written")
            return
        self.raw.setToolTip(
            "The value as written; edit it and press Enter to reload the controls"
        )
        self._gradient = gradient
        self._rebuild_stops()
        self._refresh()
        self.changed.emit()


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
        self.gradient: GradientField | None = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        url_match = _URL_RE.match(value.strip())
        number_match = _NUMBER_RE.match(value.strip())
        border_parts = split_border(value) if prop in BORDER_PROPERTIES else None
        gradient_value = parse_gradient(value)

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
        elif gradient_value is not None:
            self._mode = "gradient"
            self.gradient = GradientField(value)
            self.gradient.changed.connect(self.changed)
            layout.addWidget(self.gradient, 1)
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
        """Which control this field uses: icon, gradient, border, color, number, choice, text."""
        return self._mode

    def value(self) -> str:
        if self._mode == "icon" and self.combo is not None:
            reference = self.combo.currentData() or self.combo.currentText()
            return f"url({reference})"
        if self._mode == "gradient" and self.gradient is not None:
            return self.gradient.value()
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
            field.setFocus()
            if field.color is not None:
                field.color.line.setFocus()
                field.color.line.selectAll()
            elif field.gradient is not None:
                field.gradient.raw.setFocus()
                field.gradient.raw.selectAll()
            elif field.border is not None:
                field.border.focus_first()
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
