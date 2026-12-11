"""Value kinds for the QSS designer: parsing, conversion and notation.

The UI never rewrites a value it did not edit: these helpers keep the notation a
theme used (`rgba()` alpha on the QSS 0-255 scale, shorthand colours, gradient
stops exactly as written), so a designer change patches one value and leaves the
rest of the stylesheet byte-identical.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field as dataclass_field

from PySide6.QtGui import QColor

__all__ = [
    "BORDER_PROPERTIES",
    "BORDER_STYLES",
    "CHOICES",
    "GradientStop",
    "KINDS",
    "KIND_LABELS",
    "LinearGradient",
    "URL_PROPERTIES",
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


def _finite_number(text: str) -> float | None:
    """``text`` as a finite float; ``None`` when it is not a QSS number.

    ``float()`` also accepts ``nan`` and ``inf``, which no Qt coordinate or stop
    position can hold, so they count as malformed here instead of reaching the
    painter.
    """
    try:
        number = float(text)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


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
            number = _finite_number(raw)
            if number is None:
                return None
            gradient.coords[key] = number
            gradient.written.add(key)
        elif key == "stop":
            position_text, _, colour_text = raw.partition(" ")
            colour = parse_color(colour_text.strip())
            position = _finite_number(position_text)
            if position is None or colour is None:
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
