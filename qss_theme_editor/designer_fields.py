"""Individual designer controls: colour, border, gradient and sides."""

from __future__ import annotations

import re

from PySide6.QtCore import QPointF, QRect, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from qss_theme_editor.designer_values import (
    _GRADIENT_KEYS,
    BORDER_STYLES,
    GradientStop,
    LinearGradient,
    _format_gradient_color,
    format_color,
    format_gradient,
    parse_box,
    parse_color,
    parse_gradient,
    split_border,
)

__all__ = [
    "BorderField",
    "BoxField",
    "ColorField",
    "GradientField",
    "GradientPreview",
]

#: Inline swatch styles replace the widget style, so the focus ring is drawn here.
FOCUS_RING = "QPushButton:focus { border: 2px solid #1a73e8; }"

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
        self.swatch.setToolTip("Pick a colour (press Space or Enter to open the picker)")
        self.swatch.setAccessibleName("Colour")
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
            self.swatch.setStyleSheet(FOCUS_RING + "QPushButton { background: #cccccc; border: 1px solid #888; }")
            self.swatch.setToolTip(f"{self._value or 'no colour'} (not a colour value)")
            self.swatch.setAccessibleDescription(self._value or "no colour")
            return
        self.swatch.setStyleSheet(
            FOCUS_RING
            + "QPushButton { border: 1px solid #666; background: "
            f"rgba({color.red()}, {color.green()}, {color.blue()}, {color.alpha()}); }}"
        )
        self.swatch.setToolTip(f"{self._value} — click to pick a colour")
        self.swatch.setAccessibleDescription(self._value)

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
        self.width_box.setAccessibleName("Border width")
        self.style_combo = QComboBox()
        self.style_combo.setMinimumWidth(88)
        self.style_combo.setEditable(True)
        self.style_combo.addItems(BORDER_STYLES)
        self.style_combo.setAccessibleName("Border style")
        self.color_field = ColorField()
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(("Colour", "Gradient"))
        self.mode_combo.setToolTip("Edit the border colour as one colour or as a gradient")
        self.mode_combo.setAccessibleName("Border colour kind")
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
        parsed = re.match(r"^(-?\d+)\s*([a-z%]*)$", width or "", re.IGNORECASE)
        self._has_width = bool(width)
        # keep the unit the theme used: only the number is edited here
        self._width_suffix = parsed.group(2).lower() if parsed else ""
        self.width_box.setSuffix(f" {self._width_suffix}" if self._width_suffix else "")
        self.width_box.blockSignals(True)
        self.width_box.setValue(int(parsed.group(1)) if parsed else 0)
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
        self.setAccessibleName("Gradient preview")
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
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setToolTip(
            "Drag the handles to change the gradient direction; Space selects a "
            "handle and the arrow keys move it"
        )
        self.setAccessibleName("Gradient direction")
        self._gradient: LinearGradient | None = None
        self._dragging: str | None = None
        self._active = "start"
        self._update_description()

    def _update_description(self) -> None:
        self.setAccessibleDescription(
            f"Selected handle: {self._active}. Space switches handle, the arrow "
            "keys move it by 0.05, Shift moves it by 0.2."
        )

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
            self._active = nearest
            self._update_description()
            self.setFocus()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt name
        if self._dragging is None:
            return
        x, y = self._to_units(event.position())
        self.dragged.emit(self._dragging, x, y)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt name
        self._dragging = None

    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt name
        """Move the selected handle with the arrow keys; Space switches handle."""
        if self._gradient is None:
            super().keyPressEvent(event)
            return
        key = event.key()
        if key in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._active = "end" if self._active == "start" else "start"
            self._update_description()
            self.update()
            event.accept()
            return
        step = 0.2 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 0.05
        moves = {
            Qt.Key.Key_Left: (-step, 0.0),
            Qt.Key.Key_Right: (step, 0.0),
            Qt.Key.Key_Up: (0.0, -step),
            Qt.Key.Key_Down: (0.0, step),
        }
        if key not in moves:
            super().keyPressEvent(event)
            return
        dx, dy = moves[key]
        point = self._gradient.start if self._active == "start" else self._gradient.end
        x = round(max(0.0, min(1.0, point[0] + dx)), 2)
        y = round(max(0.0, min(1.0, point[1] + dy)), 2)
        self.dragged.emit(self._active, x, y)
        event.accept()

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
        if self.hasFocus():
            painter.setPen(Qt.PenStyle.DashLine)
            painter.drawRect(self.rect().adjusted(0, 0, -1, -1))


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
        self.spread_combo.setAccessibleName("Gradient spread")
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
        self.add_button.setAccessibleName("Add gradient stop")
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
        if gradient is None:
            # keep the text as written, but do not leave the previous gradient
            # painted as if it were this value
            self._gradient = None
            self._rebuild_stops()
            self._refresh()
            return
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
            position.setAccessibleName(f"Stop {index + 1} position")
            position.valueChanged.connect(
                lambda number, index=index: self._on_position_changed(index, number)
            )

            swatch = QPushButton()
            swatch.setFixedSize(22, 22)
            swatch.setToolTip("Pick this stop's colour")
            swatch.setAccessibleName(f"Stop {index + 1} colour")
            swatch.setAccessibleDescription(stop.text)
            swatch.setStyleSheet(
                FOCUS_RING
                + "QPushButton { border: 1px solid #666; background: "
                f"{stop.color.name(QColor.NameFormat.HexArgb)}; }}"
            )
            swatch.clicked.connect(
                lambda _checked=False, index=index: self._pick_stop_color(index)
            )

            remove = QPushButton("\u2212")
            remove.setFixedSize(22, 22)
            remove.setEnabled(removable)
            remove.setToolTip("Remove this stop")
            remove.setAccessibleName(f"Remove stop {index + 1}")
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
            self.preview.setAccessibleDescription(self.value())
            self.preview.setToolTip(
                "The gradient this value holds"
                if self._gradient is not None
                else f"{self._text or 'no value'} (not a gradient value)"
            )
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
            spin.setAccessibleName(f"{side} length")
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
