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
    assert meta["license"] == "MIT"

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


def test_duplicate_references_point_at_existing_themes() -> None:
    for name in NAMES:
        duplicate = meta_for(name).get("duplicate_of")
        if duplicate:
            assert (THEMES / duplicate).is_dir(), f"{name} points at missing theme {duplicate}"
