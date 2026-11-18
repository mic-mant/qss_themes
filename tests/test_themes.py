"""The theme directories are complete, consistent and self-contained.

The set of themes is whatever is in ``themes/`` right now: the editor is meant to
rename and rework them, so these tests check invariants that must hold for any
theme instead of a hard-coded list of names.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from qss_theme_editor.qss_doc import QssDocument

ROOT = Path(__file__).resolve().parent.parent
THEMES = ROOT / "themes"

URL_RE = re.compile(r"url\(\s*(['\"]?)([^)'\"]+)\1\s*\)", re.IGNORECASE)


def theme_names() -> list[str]:
    return sorted(p.name for p in THEMES.iterdir() if (p / "meta.json").is_file())


NAMES = theme_names()


def meta_for(name: str) -> dict:
    return json.loads((THEMES / name / "meta.json").read_text(encoding="utf-8"))


def test_there_is_at_least_one_theme() -> None:
    assert NAMES, "no theme directories found"
    for name in NAMES:
        assert (THEMES / name / "meta.json").is_file()


@pytest.mark.parametrize("name", NAMES)
def test_theme_directory_is_complete(name: str) -> None:
    meta = meta_for(name)
    stylesheet = THEMES / name / str(meta["stylesheet"])

    assert meta["name"] == name, "meta.name must match the directory"
    assert meta["slug"] == str(meta["slug"]).lower()
    assert stylesheet.is_file(), f"missing stylesheet {stylesheet}"
    assert re.fullmatch(r"[0-9a-f]{64}", meta["sha256"])
    assert meta["bytes"] > 0
    assert meta["license"], "every theme must declare its license"

    for asset in meta["assets"]:
        assert (THEMES / name / asset).is_file(), f"{name}: missing {asset}"


@pytest.mark.parametrize("name", NAMES)
def test_stylesheet_is_loadable(name: str) -> None:
    text = (THEMES / name / str(meta_for(name)["stylesheet"])).read_text(encoding="utf-8")

    assert "\r" not in text, "line endings must be LF"
    assert text.lstrip().startswith("/*"), "attribution header missing"
    assert text.count("{") == text.count("}"), "unbalanced braces"
    assert text.endswith("\n")


@pytest.mark.parametrize("name", NAMES)
def test_assets_match_the_stylesheet(name: str) -> None:
    meta = meta_for(name)
    theme_dir = THEMES / name
    text = (theme_dir / str(meta["stylesheet"])).read_text(encoding="utf-8")

    references = [
        match[1]
        for match in URL_RE.findall(text)
        if not match[1].lower().startswith(("data:", ":/", "http"))
    ]
    assert set(references) == set(meta["assets"]), "meta.assets must match url() references"

    icons = [reference for reference in set(references) if reference.endswith(".svg")]
    assert len(icons) == meta["icon_count"]

    palette = meta["palette"]
    if not icons:
        assert palette is None
        return

    assert palette and palette["icon"].startswith("#")
    for reference in icons:
        svg = (theme_dir / reference).read_text(encoding="utf-8")
        assert "currentColor" not in svg, f"{name}/{reference} still uses currentColor"
        assert palette["icon"] in svg, f"{name}/{reference} lacks the baked icon colour"
        assert "<?xml" not in svg


def test_upstream_themes_keep_the_mit_license() -> None:
    for name in NAMES:
        meta = meta_for(name)
        upstream = meta.get("upstream") or {}
        if str(upstream.get("repository", "")).endswith(
            "Enhanced-Qt-StyleSheets-Collection"
        ):
            assert meta["license"] == "MIT", f"{name}: upstream themes are MIT"


def components_for(name: str) -> set[str]:
    meta = meta_for(name)
    text = (THEMES / name / str(meta["stylesheet"])).read_text(encoding="utf-8")
    return set(QssDocument.parse(text).components())


def test_every_theme_styles_the_same_components() -> None:
    """Switching themes must never leave a widget on the platform look."""
    sets = {name: components_for(name) for name in NAMES}
    reference_name = NAMES[0]
    reference = sets[reference_name]
    for name, components in sets.items():
        assert components == reference, (
            f"{name} differs from {reference_name}: missing "
            f"{sorted(reference - components)}, extra {sorted(components - reference)}"
        )


def test_every_theme_has_a_base_rule_for_each_component() -> None:
    """A class styled only through ``#id``/``::sub-control`` rules still leaks the
    platform look onto its plain instances, so every component needs a base rule."""
    for name in NAMES:
        meta = meta_for(name)
        document = QssDocument.parse(
            (THEMES / name / str(meta["stylesheet"])).read_text(encoding="utf-8")
        )
        selectors = {
            part.strip() for rule in document.rules for part in rule.selector.split(",")
        }
        missing = sorted(set(document.components()) - selectors)
        assert not missing, f"{name} has no base rule for: {missing}"


#: Qt paints these parts with the window palette, so a theme that styles the
#: widget but not the part still shows the system accent colour.
PALETTE_SENSITIVE = {
    "QProgressBar": "background",
    "QProgressBar::chunk": "background",
    "QLCDNumber": "background",
}

#: Windows 11 underlines a focused text field with the accent colour unless the
#: sheet gives the widget a frame of its own.
TEXT_FIELDS = (
    "QLineEdit",
    "QTextEdit",
    "QPlainTextEdit",
    "QSpinBox",
    "QDoubleSpinBox",
    "QDateEdit",
    "QTimeEdit",
    "QDateTimeEdit",
    "QComboBox",
    "QFontComboBox",
)

SELECTION_VIEWS = {
    "QListView": ("QListView", "QAbstractItemView"),
    "QListWidget": ("QListWidget", "QListView", "QAbstractItemView"),
    "QTableView": ("QTableView", "QAbstractItemView"),
    "QTableWidget": ("QTableWidget", "QTableView", "QAbstractItemView"),
    "QTreeView": ("QTreeView", "QAbstractItemView"),
    "QTreeWidget": ("QTreeWidget", "QTreeView", "QAbstractItemView"),
}

BARE_COLOUR_RE = re.compile(r"(?<![#\w-])(?:background-)?colou?r\s*:\s*[0-9a-fA-F]{6}\s*;")


def declared_properties(document: QssDocument) -> dict[str, set[str]]:
    declared: dict[str, set[str]] = {}
    for rule in document.rules:
        for selector in rule.selector.split(","):
            declared.setdefault(selector.strip().lower(), set()).update(
                declaration.property.lower() for declaration in rule.declarations
            )
    return declared


def test_every_theme_covers_the_parts_qt_paints_from_the_palette() -> None:
    """Selection, alternating rows and progress chunks must not come from the OS."""
    for name in NAMES:
        document = QssDocument.parse(
            (THEMES / name / str(meta_for(name)["stylesheet"])).read_text(encoding="utf-8")
        )
        declared = declared_properties(document)
        for selector, prefix in PALETTE_SENSITIVE.items():
            properties = declared.get(selector.lower(), set())
            assert any(prop.startswith(prefix) for prop in properties), (
                f"{name}: {selector} has no {prefix}, so Qt draws it from the palette"
            )
        for view, parents in SELECTION_VIEWS.items():
            covered = any(
                {"selection-background-color", "alternate-background-color"}
                <= declared.get(parent.lower(), set())
                for parent in parents
            )
            assert covered, (
                f"{name}: {view} rows would use the system selection or alternating colour"
            )
            # Windows 11 paints the current row with QPalette::Accent and ignores
            # selection-background-color; only an ::item rule takes the painting back.
            painted = any(
                {"background", "background-color"}
                & declared.get(f"{parent.lower()}::item:selected", set())
                for parent in parents
            )
            assert painted, f"{name}: {view} selection would show the Windows accent"
        for field in TEXT_FIELDS:
            properties = declared.get(field.lower(), set())
            assert any(prop.startswith("border") for prop in properties), (
                f"{name}: {field} has no frame, so focusing it draws the Windows accent"
            )
        for tree in ("QTreeView", "QTreeWidget"):
            branch = declared.get(f"{tree.lower()}::branch:selected", set())
            assert {"background", "background-color"} & branch, (
                f"{name}: {tree} paints a 2 px accent bar beside the current row"
            )
        default_button = declared.get("qpushbutton:default", set())
        assert any(prop.startswith("border") for prop in default_button), (
            f"{name}: the default button frame would be drawn by the platform style"
        )


def test_no_theme_sets_a_colour_without_the_hash() -> None:
    """``color: 808080;`` is silently dropped by the QSS parser."""
    for name in NAMES:
        text = (THEMES / name / str(meta_for(name)["stylesheet"])).read_text(encoding="utf-8")
        match = BARE_COLOUR_RE.search(text)
        assert match is None, f"{name}: {match.group(0)!r} is ignored by Qt"


def test_starter_theme_covers_every_component() -> None:
    """``ThemeRegistry.create`` seeds a new theme from this sheet."""
    from qss_theme_editor.starter import starter_stylesheet

    document = QssDocument.parse(starter_stylesheet())
    selectors = {
        part.strip() for rule in document.rules for part in rule.selector.split(",")
    }
    assert not [name for name in document.components() if name not in selectors]

    expected: set[str] = set()
    for name in NAMES:
        expected |= components_for(name)
    assert expected <= set(document.components())


def test_duplicate_references_point_at_existing_themes() -> None:
    for name in NAMES:
        duplicate = meta_for(name).get("duplicate_of")
        if duplicate:
            assert (THEMES / duplicate).is_dir(), f"{name} points at missing theme {duplicate}"
