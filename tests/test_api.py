"""The public API: registry lookups, url rewriting, export."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

from qss_themes import (
    Theme,
    ThemeNotFoundError,
    ThemeRegistry,
    check_assets,
    default_theme_root,
    load_theme,
    rewrite_urls,
)
from qss_theme_editor.qss_doc import QssDocument

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def registry() -> ThemeRegistry:
    return ThemeRegistry()


def first_theme(registry: ThemeRegistry) -> Theme:
    theme = next(iter(registry), None)
    if theme is None:
        pytest.skip("no themes available")
    return theme


def theme_with_icons(registry: ThemeRegistry) -> Theme:
    theme = next((candidate for candidate in registry if candidate.icons), None)
    if theme is None:
        pytest.skip("no theme references icons")
    return theme


def theme_with_component(registry: ThemeRegistry, component: str) -> Theme:
    for theme in registry:
        if component in QssDocument.parse(theme.stylesheet).components():
            return theme
    pytest.skip(f"no theme styles {component}")


def test_registry_lists_what_is_on_disk(registry: ThemeRegistry) -> None:
    expected = sorted(
        (p.name for p in registry.root.iterdir() if (p / "meta.json").is_file()),
        key=str.lower,
    )
    assert list(registry.names()) == expected
    assert len(registry) == len(registry.themes()) == len(expected)
    assert registry.root == default_theme_root()
    for theme in registry:
        assert isinstance(theme, Theme)
        assert theme.directory.is_dir()


def test_lookup_accepts_name_and_slug(registry: ThemeRegistry) -> None:
    theme = first_theme(registry)
    assert registry[theme.name] is theme or registry[theme.name].name == theme.name
    assert registry.require(theme.name.lower()).name == theme.name
    assert registry.get(f"  {theme.name.upper()} ").name == theme.name
    assert theme.slug in registry
    assert "definitely-not-a-theme" not in registry
    assert registry.get("definitely-not-a-theme") is None


def test_unknown_theme_names_the_alternatives(registry: ThemeRegistry) -> None:
    with pytest.raises(ThemeNotFoundError) as excinfo:
        registry["DoesNotExist"]
    message = str(excinfo.value)
    assert "DoesNotExist" in message
    assert registry.names()[0] in message


def test_theme_exposes_its_metadata(registry: ThemeRegistry) -> None:
    theme = theme_with_icons(registry)
    meta = theme.meta

    assert theme.slug
    assert theme.license == meta["license"]
    assert theme.palette == meta["palette"]
    assert theme.colour == meta["palette"]["icon"]
    assert len(theme.icons) == meta["icon_count"]
    assert theme.icon("dropdown").name == "dropdown.svg"
    assert theme.upstream["repository"].endswith("Enhanced-Qt-StyleSheets-Collection")

    with pytest.raises(KeyError):
        theme.icon("not-an-icon")

    duplicate = next((item for item in registry if item.duplicate_of), None)
    if duplicate is not None:
        assert duplicate.duplicate_of in registry


def test_qss_is_ready_for_qt(registry: ThemeRegistry) -> None:
    theme = theme_with_icons(registry)
    reference = next(iter(theme.icons.values()))

    assert f"url({reference.relative_to(theme.directory).as_posix()})" in theme.stylesheet
    assert "url(icons/" not in theme.qss
    assert f'url("{reference.resolve().as_posix()}")' in theme.qss


def test_every_theme_rewrites_to_existing_assets(registry: ThemeRegistry) -> None:
    for theme in registry:
        assert check_assets(theme.directory) == ()
        assert theme.qss.count("{") == theme.stylesheet.count("{")
        assert 'url("' in theme.qss or not theme.icons


def test_save_writes_the_theme_in_place(registry: ThemeRegistry, tmp_path: Path) -> None:
    root = tmp_path / "themes"
    shutil.copytree(registry.root, root)
    copy = ThemeRegistry(root)
    theme = first_theme(copy)
    edited = theme.stylesheet + "\nQToolBox { color: #abcdef; }\n"

    saved = copy.save(theme.name, edited)

    assert saved.stylesheet == edited
    assert saved.stylesheet_path.read_text(encoding="utf-8") == edited
    meta = json.loads((root / theme.name / "meta.json").read_text(encoding="utf-8"))
    assert meta["sha256"] == hashlib.sha256(edited.encode("utf-8")).hexdigest()
    assert meta["bytes"] == len(edited.encode("utf-8"))
    # a fresh registry (what reopening the editor does) sees the saved file
    assert "QToolBox { color: #abcdef; }" in ThemeRegistry(root)[theme.name].stylesheet


def test_save_normalises_line_endings(registry: ThemeRegistry, tmp_path: Path) -> None:
    root = tmp_path / "themes"
    shutil.copytree(registry.root, root)
    copy = ThemeRegistry(root)
    theme = first_theme(copy)

    saved = copy.save(theme.name, "QWidget {\r\n    color: #ffffff;\r\n}")

    text = saved.stylesheet_path.read_text(encoding="utf-8")
    assert "\r" not in text
    assert text.endswith("}\n")


def test_save_round_trips_the_on_disk_stylesheet(
    registry: ThemeRegistry, tmp_path: Path
) -> None:
    theme = first_theme(registry)
    target = theme.save(tmp_path / "nested" / "theme.qss")
    assert target.read_text(encoding="utf-8") == theme.stylesheet


def test_strict_rewriting_rejects_missing_assets(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        rewrite_urls("QWidget { image: url(nope.svg); }", tmp_path)
    loose = rewrite_urls("QWidget { image: url(nope.svg); }", tmp_path, strict=False)
    assert 'url("' in loose


def test_non_file_urls_survive_rewriting(tmp_path: Path) -> None:
    qss = "QWidget { image: url(data:image/png;base64,AA); } QToolButton { image: url(:/icons/a.svg); }"
    assert rewrite_urls(qss, tmp_path) == qss


def test_load_theme_reads_a_single_directory(registry: ThemeRegistry) -> None:
    theme = first_theme(registry)
    loaded = load_theme(theme.directory)
    assert loaded.name == theme.name
    assert loaded.stylesheet == theme.stylesheet


def test_registry_accepts_another_root(registry: ThemeRegistry) -> None:
    custom = ThemeRegistry(registry.root)
    assert custom.names() == registry.names()
    assert len(ThemeRegistry(first_theme(registry).directory)) == 0  # no theme dirs inside
    with pytest.raises(NotADirectoryError):
        ThemeRegistry(registry.root / "missing")
