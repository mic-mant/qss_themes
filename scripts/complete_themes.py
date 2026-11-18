"""Give every theme the component rules it is missing.

The bundled themes come from different sources and started life as partial
stylesheets: NeonButtons only styles buttons, ConsoleStyle a handful of
containers. An app that lets the user switch themes needs every theme to style
every component, otherwise the widgets a theme never mentions fall back to the
platform look and the window ends up half skinned.

For each class in :data:`COMPONENTS` that a theme does not style, this script
appends rules built from that theme's own palette (base, panel, field, text,
border, accent), so the generated skin matches the theme instead of fighting
it. The block is spliced in after the attribution header and before the theme's
own rules: QSS gives the last of two equally specific rules the last word, so
`QWidget` defaults must come first or they would override the theme's button
and label rules.

Missing classes are only half of it. Qt paints some parts from the widget
palette unless the stylesheet covers them, so a theme can style `QProgressBar`
and still show the system accent inside the bar: progress chunks, item-view
selection and alternating rows, LCD backgrounds and focus rings are the usual
culprits. :func:`gap_fillers` lists those parts; whatever a theme leaves open is
appended *after* its rules, because here the generated rule has to win over the
half-complete rule the theme already has.

Usage::

    python scripts/complete_themes.py            # add the missing rules
    python scripts/complete_themes.py --check    # exit 1 when a theme has gaps
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

THEMES_DIR = Path(__file__).resolve().parent.parent / "themes"

COLOR_RE = re.compile(
    r"^(#[0-9a-fA-F]{3,8}|rgba?\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*(?:,\s*[\d.]+\s*)?\))$"
)
BORDER_PROPERTIES = {"border", "border-top", "border-right", "border-bottom", "border-left"}
BACKGROUND_PROPERTIES = {"background", "background-color"}
DARK_TEXT = "#f0f0f0"
LIGHT_TEXT = "#101010"

#: ``color: 808080;`` is silently dropped by Qt; the hex needs its ``#``.
BARE_COLOUR_RE = re.compile(r"(?<![#\w-])((?:background-)?colou?r\s*:\s*)([0-9a-fA-F]{6})(\s*;)")


# -- colours ------------------------------------------------------------------


def to_rgb(value: str) -> tuple[int, int, int] | None:
    """Parse ``#rgb``, ``#rrggbb``, ``#aarrggbb``, ``rgb()``/``rgba()`` or ``None``."""
    text = value.strip().lower()
    if text.startswith("#"):
        digits = text[1:]
        if len(digits) == 3:
            digits = "".join(channel * 2 for channel in digits)
        elif len(digits) == 8:
            digits = digits[2:]
        if len(digits) != 6:
            return None
        try:
            return tuple(int(digits[index : index + 2], 16) for index in (0, 2, 4))  # type: ignore[return-value]
        except ValueError:
            return None
    match = re.fullmatch(
        r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*[\d.]+\s*)?\)", text
    )
    if match:
        return tuple(min(255, int(channel)) for channel in match.groups())  # type: ignore[return-value]
    return None


def to_hex(rgb: tuple[int, int, int]) -> str:
    return "#" + "".join(f"{max(0, min(255, channel)):02x}" for channel in rgb)


def shift(value: str, delta: int) -> str:
    """Lighten (positive) or darken (negative) a colour, keeping it opaque."""
    rgb = to_rgb(value)
    if rgb is None:
        return value
    return to_hex(tuple(channel + delta for channel in rgb))  # type: ignore[arg-type]


def luma(value: str) -> float:
    rgb = to_rgb(value)
    if rgb is None:
        return 128.0
    red, green, blue = rgb
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def distance(first: str, second: str) -> float:
    left, right = to_rgb(first), to_rgb(second)
    if left is None or right is None:
        return 0.0
    return sum((a - b) ** 2 for a, b in zip(left, right)) ** 0.5


def saturation(value: str) -> float:
    rgb = to_rgb(value)
    if rgb is None:
        return 0.0
    red, green, blue = rgb
    high, low = max(rgb), min(rgb)
    return 0.0 if high == 0 else (high - low) / high


def contrast(value: str) -> str:
    return DARK_TEXT if luma(value) < 128 else LIGHT_TEXT


# -- reading a theme ----------------------------------------------------------


def declarations(stylesheet: str) -> list[tuple[str, str, str]]:
    """Flatten the stylesheet into ``(selector, property, value)`` triples."""
    from qss_theme_editor.qss_doc import QssDocument

    flattened: list[tuple[str, str, str]] = []
    for rule in QssDocument.parse(stylesheet).rules:
        for selector in rule.selector.split(","):
            for declaration in rule.declarations:
                flattened.append((selector.strip().lower(), declaration.property, declaration.value))
    return flattened


def find_colour(
    flattened: Iterable[tuple[str, str, str]], selectors: Iterable[str], properties: Iterable[str]
) -> str | None:
    """First parsable colour for one of ``selectors`` using one of ``properties``."""
    wanted = [selector.lower() for selector in selectors]
    wanted_properties = {prop.lower() for prop in properties}
    for selector in wanted:
        for name, prop, value in flattened:
            if name != selector or prop not in wanted_properties:
                continue
            if prop in BORDER_PROPERTIES:
                for token in value.split():
                    if COLOR_RE.match(token):
                        return token
                continue
            if COLOR_RE.match(value.strip()):
                return value.strip()
    return None


def most_saturated(flattened: Iterable[tuple[str, str, str]], base: str) -> str | None:
    """The most vivid colour in the theme, used when it declares no selection colour."""
    best: tuple[float, str] | None = None
    for _name, _prop, value in flattened:
        for raw_token in value.split():
            # gradients leave trailing commas: ``stop:0 #C0DB50,``
            token = raw_token.strip(" ,;")
            if not COLOR_RE.match(token):
                continue
            if saturation(token) < 0.35 or distance(token, base) < 40:
                continue
            if not 40 <= luma(token) <= 225:
                continue
            score = saturation(token) * luma(token) ** 0.3
            if best is None or score > best[0]:
                best = (score, token)
    return best[1] if best else None


def neutral_border(flattened: Iterable[tuple[str, str, str]], base: str) -> str:
    """A border colour that reads as a divider, not as an accent.

    Some themes draw coloured borders on buttons (ManjaroMix has a green one);
    using that for every panel and input would turn the skin neon, so saturated
    candidates are skipped in favour of a neutral one or a derived shade.
    """
    for selectors in (
        ["QLineEdit"],
        ["QGroupBox"],
        ["QHeaderView"],
        ["QComboBox"],
        ["QPushButton"],
        ["QFrame"],
    ):
        colour = find_colour(
            flattened,
            selectors,
            ["border-color", "border", "border-top-color", "border-bottom-color"],
        )
        if colour and saturation(colour) <= 0.35 and distance(colour, base) >= 10:
            return colour
    return shift(base, 30 if luma(base) < 128 else -40)


def visible_accent(
    flattened: Iterable[tuple[str, str, str]], base: str, field: str, text: str, border: str
) -> str:
    """A colour that stands out on both the base and the field surfaces."""
    candidates: list[str] = []
    selection = find_colour(
        flattened,
        ["QTextEdit", "QPlainTextEdit", "QLineEdit", "QComboBox", "QTabBar"],
        ["selection-background-color"],
    )
    if selection:
        candidates.append(selection)
    chunk = find_colour(flattened, ["QProgressBar::chunk"], BACKGROUND_PROPERTIES)
    if chunk:
        candidates.append(chunk)
    vivid = most_saturated(flattened, base)
    if vivid:
        candidates.append(vivid)
    candidates.append(text)
    for candidate in candidates:
        if distance(candidate, base) >= 45 and distance(candidate, field) >= 30:
            return candidate
    return border


def infer_palette(stylesheet: str) -> dict[str, str]:
    """Derive the colours the generated rules are written with."""
    flattened = declarations(stylesheet)

    base = find_colour(
        flattened,
        ["QWidget", "QMainWindow", "QDialog", "QTextEdit", "QPlainTextEdit", "QPushButton"],
        BACKGROUND_PROPERTIES,
    ) or "#202020"

    text = find_colour(
        flattened,
        ["QWidget", "QLabel", "QPlainTextEdit", "QMenu", "QPushButton"],
        ["color"],
    ) or contrast(base)
    if distance(text, base) < 70:
        text = contrast(base)

    border = neutral_border(flattened, base)

    dark = luma(base) < 128
    panel = find_colour(
        flattened, ["QMainWindow", "QMenu", "QToolBar", "QHeaderView"], BACKGROUND_PROPERTIES
    )
    if panel is None or distance(panel, base) < 6:
        panel = shift(base, 16 if dark else -12)

    field = (
        find_colour(
            flattened,
            ["QLineEdit", "QTextEdit", "QPlainTextEdit", "QComboBox"],
            BACKGROUND_PROPERTIES,
        )
        or shift(base, -12 if dark else 14)
    )
    if distance(field, base) < 1:
        # a black theme cannot go darker than black: use the panel shade instead
        field = panel
    alternate = (
        find_colour(
            flattened,
            ["QTreeView", "QTableView", "QListView", "QListWidget", "QTableWidget"],
            ["alternate-background-color"],
        )
        or shift(base, 8 if dark else -8)
    )

    return {
        "base": base,
        "panel": panel,
        "field": field,
        "alt": alternate,
        "text": text,
        "border": border,
        "accent": visible_accent(flattened, base, field, text, border),
    }


# -- the component rules ------------------------------------------------------


def rules_for(selector: str, palette: dict[str, str], props: dict[str, str]) -> list:
    return [(selector, list(props.items()))]


def text_input(selector: str, palette: dict[str, str], padding: str = "3px 6px") -> list:
    return rules_for(
        selector,
        palette,
        {
            "background-color": palette["field"],
            "color": palette["text"],
            "border": f"1px solid {palette['border']}",
            "border-radius": "3px",
            "padding": padding,
            "selection-background-color": palette["accent"],
        },
    )


def item_view(selector: str, palette: dict[str, str]) -> list:
    return rules_for(
        selector,
        palette,
        {
            "background-color": palette["field"],
            "alternate-background-color": palette["alt"],
            "color": palette["text"],
            "border": f"1px solid {palette['border']}",
            "selection-background-color": palette["accent"],
            "selection-color": palette["text"],
        },
    )


def scroll_bar(palette: dict[str, str]) -> list:
    rules: list = [
        ("QScrollBar", [("background-color", palette["field"]), ("border", "none")])
    ]
    for orientation, thickness, extent in (
        ("vertical", "width", "height"),
        ("horizontal", "height", "width"),
    ):
        rules.append(
            (
                f"QScrollBar:{orientation}",
                [
                    ("background", palette["field"]),
                    (thickness, "12px"),
                    ("margin", "0"),
                    ("border", "none"),
                ],
            )
        )
        rules.append(
            (
                f"QScrollBar::handle:{orientation}",
                [
                    ("background", palette["border"]),
                    ("border-radius", "4px"),
                    (f"min-{extent}", "24px"),
                ],
            )
        )
        rules.append(
            (f"QScrollBar::handle:{orientation}:hover", [("background", palette["accent"])])
        )
        rules.append(
            (
                f"QScrollBar::add-line:{orientation}, QScrollBar::sub-line:{orientation}",
                [(extent, "0")],
            )
        )
    return rules


def slider(palette: dict[str, str]) -> list:
    rules: list = [("QSlider", [("background-color", "transparent")])]
    for orientation in ("horizontal", "vertical"):
        horizontal = orientation == "horizontal"
        rules.append(
            (
                f"QSlider::groove:{orientation}",
                [
                    ("background", palette["field"]),
                    ("border", f"1px solid {palette['border']}"),
                    ("border-radius", "2px"),
                    ("height" if horizontal else "width", "4px"),
                ],
            )
        )
        rules.append(
            (
                f"QSlider::handle:{orientation}",
                [
                    ("background", palette["accent"]),
                    ("border-radius", "6px"),
                    ("width", "12px"),
                    ("height", "12px"),
                    ("margin", "-4px 0" if horizontal else "0 -4px"),
                ],
            )
        )
    return rules


def button(selector: str, palette: dict[str, str], padding: str) -> list:
    return [
        (
            selector,
            [
                ("background-color", palette["field"]),
                ("color", palette["text"]),
                ("border", f"1px solid {palette['border']}"),
                ("border-radius", "3px"),
                ("padding", padding),
            ],
        ),
        (
            f"{selector}:hover",
            [("background-color", palette["panel"]), ("border-color", palette["accent"])],
        ),
        (
            f"{selector}:disabled",
            [("color", palette["alt"]), ("border-color", palette["alt"])],
        ),
    ]


def build_rules() -> dict:
    """Component class -> callable producing its rules from a palette."""

    return {
        "QWidget": lambda p: rules_for(
            "QWidget", p, {"background-color": p["base"], "color": p["text"]}
        ),
        "QMainWindow": lambda p: rules_for("QMainWindow", p, {"background-color": p["base"]}),
        "QDialog": lambda p: rules_for(
            "QDialog", p, {"background-color": p["base"], "color": p["text"]}
        ),
        "QColorDialog": lambda p: rules_for(
            "QColorDialog", p, {"background-color": p["base"], "color": p["text"]}
        ),
        "QLabel": lambda p: rules_for("QLabel", p, {"color": p["text"]}),
        "QFrame": lambda p: rules_for(
            "QFrame", p, {"background-color": p["panel"], "color": p["text"]}
        ),
        "QGroupBox": lambda p: [
            (
                "QGroupBox",
                [
                    ("background-color", p["panel"]),
                    ("border", f"1px solid {p['border']}"),
                    ("border-radius", "4px"),
                    ("color", p["text"]),
                    ("margin-top", "8px"),
                    ("padding", "10px 8px 8px"),
                ],
            ),
            (
                "QGroupBox::title",
                [
                    ("subcontrol-origin", "margin"),
                    ("left", "8px"),
                    ("padding", "0 4px"),
                    ("color", p["accent"]),
                ],
            ),
        ],
        "QPushButton": lambda p: button("QPushButton", p, "3px 10px"),
        "QToolButton": lambda p: button("QToolButton", p, "3px 6px"),
        "QCheckBox": lambda p: rules_for(
            "QCheckBox", p, {"color": p["text"], "spacing": "6px"}
        ),
        "QRadioButton": lambda p: rules_for(
            "QRadioButton", p, {"color": p["text"], "spacing": "6px"}
        ),
        "QLineEdit": lambda p: text_input("QLineEdit", p),
        "QComboBox": lambda p: text_input("QComboBox", p)
        + rules_for(
            "QComboBox QAbstractItemView",
            p,
            {
                "background-color": p["field"],
                "color": p["text"],
                "border": f"1px solid {p['border']}",
                "selection-background-color": p["accent"],
            },
        ),
        "QFontComboBox": lambda p: text_input("QFontComboBox", p),
        "QSpinBox": lambda p: text_input("QSpinBox", p, "2px 4px"),
        "QDoubleSpinBox": lambda p: text_input("QDoubleSpinBox", p, "2px 4px"),
        "QDateEdit": lambda p: text_input("QDateEdit", p, "2px 4px"),
        "QDateTimeEdit": lambda p: text_input("QDateTimeEdit", p, "2px 4px"),
        "QTimeEdit": lambda p: text_input("QTimeEdit", p, "2px 4px"),
        "QTextEdit": lambda p: text_input("QTextEdit", p),
        "QTextBrowser": lambda p: text_input("QTextBrowser", p),
        "QPlainTextEdit": lambda p: text_input("QPlainTextEdit", p),
        "QListView": lambda p: item_view("QListView", p),
        "QListWidget": lambda p: item_view("QListWidget", p),
        "QTreeView": lambda p: item_view("QTreeView", p),
        "QTreeWidget": lambda p: item_view("QTreeWidget", p),
        "QTableView": lambda p: item_view("QTableView", p),
        "QTableWidget": lambda p: item_view("QTableWidget", p),
        "QHeaderView": lambda p: [
            ("QHeaderView", [("background-color", p["panel"]), ("border", "none")]),
            (
                "QHeaderView::section",
                [
                    ("background-color", p["panel"]),
                    ("color", p["text"]),
                    ("border", "none"),
                    ("border-right", f"1px solid {p['border']}"),
                    ("padding", "4px 6px"),
                ],
            ),
        ],
        "QTabWidget": lambda p: [
            ("QTabWidget", [("background-color", p["base"])]),
            (
                "QTabWidget::pane",
                [("background-color", p["base"]), ("border", f"1px solid {p['border']}")],
            ),
        ],
        "QTabBar": lambda p: [
            ("QTabBar", [("background", "transparent")]),
            (
                "QTabBar::tab",
                [
                    ("background-color", p["panel"]),
                    ("color", p["text"]),
                    ("border", f"1px solid {p['border']}"),
                    ("padding", "5px 10px"),
                ],
            ),
            (
                "QTabBar::tab:selected",
                [("background-color", p["field"]), ("color", p["accent"])],
            ),
        ],
        "QScrollArea": lambda p: rules_for(
            "QScrollArea", p, {"background-color": p["base"], "border": "none"}
        ),
        "QScrollBar": scroll_bar,
        "QSlider": slider,
        "QProgressBar": lambda p: [
            (
                "QProgressBar",
                [
                    ("background-color", p["field"]),
                    ("color", p["text"]),
                    ("border", f"1px solid {p['border']}"),
                    ("border-radius", "4px"),
                    ("text-align", "center"),
                ],
            ),
            (
                "QProgressBar::chunk",
                [("background-color", p["accent"]), ("border-radius", "3px")],
            ),
        ],
        "QMenu": lambda p: [
            (
                "QMenu",
                [
                    ("background-color", p["panel"]),
                    ("color", p["text"]),
                    ("border", f"1px solid {p['border']}"),
                ],
            ),
            ("QMenu::item", [("padding", "5px 18px")]),
            (
                "QMenu::item:selected",
                [("background-color", p["accent"]), ("color", p["text"])],
            ),
        ],
        "QMenuBar": lambda p: [
            (
                "QMenuBar",
                [("background-color", p["panel"]), ("color", p["text"])],
            ),
            ("QMenuBar::item", [("background", "transparent"), ("padding", "4px 8px")]),
            ("QMenuBar::item:selected", [("background-color", p["accent"])]),
        ],
        "QToolBar": lambda p: [
            (
                "QToolBar",
                [
                    ("background-color", p["panel"]),
                    ("border", "none"),
                    ("spacing", "4px"),
                ],
            ),
            (
                "QToolBar::separator",
                [("background", p["border"]), ("width", "1px"), ("margin", "2px 4px")],
            ),
        ],
        "QStatusBar": lambda p: rules_for(
            "QStatusBar", p, {"background-color": p["panel"], "color": p["text"]}
        ),
        "QSplitter": lambda p: [
            ("QSplitter", [("background-color", p["base"])]),
            ("QSplitter::handle", [("background-color", p["border"])]),
        ],
        "QDockWidget": lambda p: [
            (
                "QDockWidget",
                [("background-color", p["panel"]), ("color", p["text"])],
            ),
            (
                "QDockWidget::title",
                [("background-color", p["field"]), ("padding", "4px")],
            ),
        ],
        "QToolBox": lambda p: [
            ("QToolBox", [("background-color", p["panel"])]),
            (
                "QToolBox::tab",
                [
                    ("background-color", p["field"]),
                    ("color", p["text"]),
                    ("border", f"1px solid {p['border']}"),
                    ("padding", "4px 8px"),
                ],
            ),
            ("QToolBox::tab:selected", [("color", p["accent"])]),
        ],
        "QLCDNumber": lambda p: rules_for(
            "QLCDNumber", p, {"background-color": p["field"], "color": p["accent"]}
        ),
        "QCalendarWidget": lambda p: rules_for(
            "QCalendarWidget", p, {"background-color": p["field"], "color": p["text"]}
        ),
        "QToolTip": lambda p: rules_for(
            "QToolTip",
            p,
            {
                "background-color": p["panel"],
                "color": p["text"],
                "border": f"1px solid {p['border']}",
                "padding": "3px 6px",
            },
        ),
        "QMessageBox": lambda p: rules_for(
            "QMessageBox", p, {"background-color": p["panel"], "color": p["text"]}
        ),
        "QDialogButtonBox": lambda p: [
            ("QDialogButtonBox", [("background", "transparent")]),
            ("QDialogButtonBox QPushButton", [("min-width", "84px")]),
        ],
        "QFileDialog": lambda p: [
            ("QFileDialog", [("background-color", p["base"]), ("color", p["text"])]),
            (
                "QFileDialog QListView, QFileDialog QTreeView",
                [
                    ("background-color", p["field"]),
                    ("color", p["text"]),
                    ("border", f"1px solid {p['border']}"),
                    ("selection-background-color", p["accent"]),
                ],
            ),
        ],
        "QDial": lambda p: rules_for("QDial", p, {"background-color": "transparent"}),
        "QKeySequenceEdit": lambda p: text_input("QKeySequenceEdit", p, "2px 6px")
        + rules_for(
            "QKeySequenceEdit QLineEdit", p, {"background": "transparent", "border": "none"}
        ),
    }


COMPONENTS = build_rules()


# -- writing ------------------------------------------------------------------


def splice(text: str, block: str) -> str:
    """Insert ``block`` after the attribution header, before the theme's rules."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").rstrip("\n") + "\n"
    header_end = text.find("*/") if text.lstrip().startswith("/*") else -1
    if header_end == -1:
        return block + "\n" + text
    head = text[: header_end + 2]
    rest = text[header_end + 2 :].lstrip("\n")
    return f"{head}\n\n{block}\n{rest}"


def render(rules: Iterable[tuple[str, Iterable[tuple[str, str]]]]) -> str:
    blocks = []
    for selector, declarations_ in rules:
        body = "\n".join(f"    {prop}: {value};" for prop, value in declarations_)
        blocks.append(f"{selector} {{\n{body}\n}}")
    return "\n\n".join(blocks) + "\n"


def base_selectors(stylesheet: str) -> set[str]:
    """Every selector in the sheet, lowercased, one per comma-separated part."""
    from qss_theme_editor.qss_doc import QssDocument

    selectors: set[str] = set()
    for rule in QssDocument.parse(stylesheet).rules:
        for selector in rule.selector.split(","):
            selectors.add(selector.strip().lower())
    return selectors


def missing_components(stylesheet: str) -> list[str]:
    """Components without a base rule.

    A theme that only styles ``QLabel#title`` leaves every other label on the
    platform palette; the class counts as supported only when a plain ``QLabel``
    rule exists too.
    """
    present = base_selectors(stylesheet)
    return sorted(name for name in COMPONENTS if name.lower() not in present)


# -- the palette safety net ---------------------------------------------------


@dataclass(frozen=True)
class Filler:
    """A rule Qt needs before it stops painting a part from the palette."""

    selector: str
    when: str
    props: dict[str, str]
    also_covered_by: tuple[str, ...] = ()


#: Text-entry widgets the Windows 11 style underlines with the accent colour
#: while they hold focus, unless the sheet gives them a frame.
TEXT_FIELDS: tuple[str, ...] = (
    'QLineEdit',
    'QTextEdit',
    'QPlainTextEdit',
    'QSpinBox',
    'QDoubleSpinBox',
    'QDateEdit',
    'QTimeEdit',
    'QDateTimeEdit',
    'QComboBox',
    'QFontComboBox',
)

#: A view inherits selection colours from its parents, so a theme that styles
#: ``QTableView`` already covers ``QTableWidget``'s rows.
VIEW_PARENTS: dict[str, tuple[str, ...]] = {
    'QListView': ('QListView', 'QAbstractItemView'),
    'QListWidget': ('QListWidget', 'QListView', 'QAbstractItemView'),
    'QTableView': ('QTableView', 'QAbstractItemView'),
    'QTableWidget': ('QTableWidget', 'QTableView', 'QAbstractItemView'),
    'QTreeView': ('QTreeView', 'QAbstractItemView'),
    'QTreeWidget': ('QTreeWidget', 'QTreeView', 'QAbstractItemView'),
}


def gap_fillers(palette: dict[str, str]) -> list[Filler]:
    """Parts Qt draws with the window palette when the sheet does not style them."""
    field_colour = palette['field']
    border = palette['border']
    accent = palette['accent']
    selection = {
        'alternate-background-color': palette['alt'],
        'selection-background-color': accent,
        'selection-color': palette['text'],
    }
    fillers = [
        Filler(
            'QProgressBar',
            'no-background',
            {
                'background-color': field_colour,
                'border': f'1px solid {border}',
                'border-radius': '3px',
                'text-align': 'center',
                'color': palette['text'],
            },
        ),
        Filler(
            'QProgressBar::chunk',
            'no-background',
            {'background-color': accent, 'border-radius': '2px'},
        ),
        Filler('QPushButton:focus', 'missing', {'outline': 'none'}),
        Filler('QPushButton:default', 'no-border', {'border': f'1px solid {accent}'}),
        Filler('QLCDNumber', 'no-background', {'background-color': field_colour, 'color': accent}),
        Filler(
            'QCheckBox::indicator',
            'missing',
            {
                'width': '14px',
                'height': '14px',
                'border': f'1px solid {border}',
                'border-radius': '3px',
                'background-color': field_colour,
            },
        ),
        Filler(
            'QCheckBox::indicator:checked',
            'missing',
            {'background-color': accent, 'border-color': accent},
        ),
        Filler(
            'QRadioButton::indicator',
            'missing',
            {
                'width': '14px',
                'height': '14px',
                'border-radius': '7px',
                'border': f'1px solid {border}',
                'background-color': field_colour,
            },
        ),
        Filler(
            'QRadioButton::indicator:checked',
            'missing',
            {'background-color': accent, 'border-color': accent},
        ),
    ]
    fillers.extend(
        Filler(view, 'no-selection', dict(selection), parents)
        for view, parents in VIEW_PARENTS.items()
    )
    # On Windows 11 the style paints the current item with QPalette::Accent and
    # ignores selection-background-color; an ::item rule takes the paint back.
    fillers.extend(
        Filler(
            f'{view}::item:selected',
            'no-background',
            {'background-color': accent, 'color': palette['text']},
        )
        for view in VIEW_PARENTS
    )
    # ...and it paints a 2 px accent bar in the branch cell of a current tree row.
    fillers.extend(
        Filler(f'{view}::branch:selected', 'no-background', {'background-color': accent})
        for view in ('QTreeView', 'QTreeWidget')
    )
    # ...and it underlines a focused text field that brings no frame of its own.
    fillers.extend(
        Filler(
            selector,
            'no-border',
            {'border': f'1px solid {border}', 'border-radius': '4px'},
        )
        for selector in TEXT_FIELDS
    )
    return fillers


def selector_declarations(stylesheet: str) -> list[tuple[list[str], set[str]]]:
    from qss_theme_editor.qss_doc import QssDocument

    parsed: list[tuple[list[str], set[str]]] = []
    for rule in QssDocument.parse(stylesheet).rules:
        selectors = [part.strip().lower() for part in rule.selector.split(',')]
        properties = {declaration.property.lower() for declaration in rule.declarations}
        parsed.append((selectors, properties))
    return parsed


def filler_needed(parsed: list[tuple[list[str], set[str]]], filler: Filler) -> bool:
    names = {filler.selector.lower(), *(name.lower() for name in filler.also_covered_by)}
    if filler.when == 'missing':
        return not any(names & set(selectors) for selectors, _ in parsed)
    if filler.when == 'no-background':
        return not any(
            names & set(selectors)
            and any(prop.startswith('background') for prop in properties)
            for selectors, properties in parsed
        )
    if filler.when == 'no-selection':
        # alternating rows use AlternateBase and the current item uses Highlight:
        # a theme needs both before a view stops borrowing the window palette
        return not any(
            names & set(selectors)
            and {'selection-background-color', 'alternate-background-color'} <= properties
            for selectors, properties in parsed
        )
    if filler.when == 'no-border':
        # border-color alone leaves Qt drawing its own default-button frame
        return not any(
            names & set(selectors)
            and any(prop in {'border', 'border-width', 'border-style'} for prop in properties)
            for selectors, properties in parsed
        )
    raise ValueError(f'unknown filler condition: {filler.when}')


def normalise_colours(text: str) -> str:
    """Restore the ``#`` Qt needs: ``color: 808080;`` is silently dropped."""
    return BARE_COLOUR_RE.sub(
        lambda match: f'{match.group(1)}#{match.group(2)}{match.group(3)}', text
    )


def append_block(text: str, block: str) -> str:
    """Add rules at the very end, where they beat the theme's own partial rules."""
    body = text.replace('\r\n', '\n').replace('\r', '\n').rstrip('\n')
    return f'{body}\n\n{block}'


def complete(theme_dir: Path, check: bool) -> int:
    meta_path = theme_dir / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    qss_path = theme_dir / str(meta.get("stylesheet") or f"{theme_dir.name}.qss")
    text = qss_path.read_text(encoding="utf-8")
    fixed = normalise_colours(text)

    palette = infer_palette(fixed)
    missing = missing_components(fixed)
    parsed = selector_declarations(fixed)
    fillers = [filler for filler in gap_fillers(palette) if filler_needed(parsed, filler)]
    corrected = fixed != text
    if not missing and not fillers and not corrected:
        return 0
    if check:
        problems = []
        if missing:
            problems.append(f"missing {len(missing)}: {', '.join(missing)}")
        if fillers:
            problems.append("palette gaps: " + ", ".join(filler.selector for filler in fillers))
        if corrected:
            problems.append("colour literal without #")
        print(f"{theme_dir.name:<15} " + "; ".join(problems))
        return len(missing) + len(fillers) + (1 if corrected else 0)

    updated = fixed
    if missing:
        generated = render(
            rule for component in missing for rule in COMPONENTS[component](palette)
        )
        updated = splice(updated, generated)
    if fillers:
        updated = append_block(
            updated, render((filler.selector, list(filler.props.items())) for filler in fillers)
        )

    data = updated.encode("utf-8")
    qss_path.write_bytes(data)
    meta["sha256"] = hashlib.sha256(data).hexdigest()
    meta["bytes"] = len(data)
    meta_path.write_bytes((json.dumps(meta, indent=2) + "\n").encode("utf-8"))
    details = []
    if missing:
        details.append(f"+{len(missing)} components")
    if fillers:
        details.append(f"+{len(fillers)} palette gaps")
    if corrected:
        details.append("+1 colour fix")
    print(
        f"{theme_dir.name:<15} {', '.join(details)} "
        f"({palette['base']}/{palette['text']}/{palette['accent']})"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="do not write; exit 1 if any theme lacks a component",
    )
    args = parser.parse_args(argv)

    theme_dirs = sorted(p for p in THEMES_DIR.iterdir() if (p / "meta.json").is_file())
    if not theme_dirs:
        raise SystemExit(f"no themes found under {THEMES_DIR}")

    gaps = sum(complete(directory, args.check) for directory in theme_dirs)
    if args.check:
        if gaps:
            print(f"{gaps} missing component rule(s) across {len(theme_dirs)} themes")
            return 1
        print(f"all {len(theme_dirs)} themes cover the same {len(COMPONENTS)} components")
    return 0


if __name__ == "__main__":
    sys.exit(main())
