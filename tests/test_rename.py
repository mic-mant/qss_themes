"""Renaming a theme keeps directory, stylesheet, header and metadata in sync."""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

from qss_themes import ThemeRegistry, rename_theme, validate_theme_name

THEMES = Path(__file__).resolve().parent.parent / "themes"


@pytest.fixture()
def root(tmp_path: Path) -> Path:
    target = tmp_path / "themes"
    shutil.copytree(THEMES, target)
    return target


def read_meta(theme_dir: Path) -> dict:
    return json.loads((theme_dir / "meta.json").read_text(encoding="utf-8"))


def test_rename_moves_directory_and_stylesheet(root: Path) -> None:
    new_dir = rename_theme(root, "Green_Accents", "Manjaro")

    assert new_dir == root / "Manjaro"
    assert not (root / "Green_Accents").exists()
    assert (root / "Manjaro" / "Manjaro.qss").is_file()
    assert not (root / "Manjaro" / "Green_Accents.qss").exists()
    # assets stay where they are, still referenced relatively
    assert (root / "Manjaro" / "icons" / "svg" / "dropdown.svg").is_file()


def test_rename_rewrites_header_and_metadata(root: Path) -> None:
    rename_theme(root, "Green_Accents", "Manjaro")
    qss = root / "Manjaro" / "Manjaro.qss"
    text = qss.read_text(encoding="utf-8")

    assert text.startswith("/* Manjaro - Qt Style Sheet")
    assert "(Manjaro.qss)" in text
    assert "Green_Accents" not in text

    meta = read_meta(root / "Manjaro")
    assert meta["name"] == "Manjaro"
    assert meta["slug"] == "manjaro"
    assert meta["stylesheet"] == "Manjaro.qss"
    assert meta["upstream"]["path"] == "Manjaro.qss"
    assert meta["upstream"]["url"].endswith("/Manjaro.qss")
    assert meta["sha256"] == hashlib.sha256(qss.read_bytes()).hexdigest()
    assert meta["bytes"] == len(qss.read_bytes())
    assert meta["assets"], "assets metadata should survive the rename"


def test_rename_updates_references_from_other_themes(root: Path) -> None:
    # no bundled theme duplicates another one any more, so make one in the copy
    meta_path = root / "Ubuntu" / "meta.json"
    meta = read_meta(root / "Ubuntu")
    meta["duplicate_of"] = "Green_Accents"
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    rename_theme(root, "Green_Accents", "Manjaro")
    assert read_meta(root / "Ubuntu")["duplicate_of"] == "Manjaro"


def test_registry_rename_reloads_its_themes(root: Path) -> None:
    registry = ThemeRegistry(root)
    theme = registry.rename("Ubuntu", "UbuntuFlat")

    assert theme.name == "UbuntuFlat"
    assert "UbuntuFlat" in registry
    assert "Ubuntu" not in registry
    on_disk = [p for p in root.iterdir() if (p / "meta.json").is_file()]
    assert len(registry) == len(on_disk)
    assert theme.stylesheet.startswith("/* UbuntuFlat - Qt Style Sheet")


@pytest.mark.parametrize("name", ["", "  ", "with space", "bad/name", "1starts", "Qss.qss"])
def test_invalid_names_are_rejected(root: Path, name: str) -> None:
    with pytest.raises(ValueError):
        rename_theme(root, "Clear_Light", name)


def test_unknown_theme_is_rejected(root: Path) -> None:
    with pytest.raises(FileNotFoundError):
        rename_theme(root, "DoesNotExist", "Whatever")


def test_existing_target_is_refused(root: Path) -> None:
    with pytest.raises(FileExistsError):
        rename_theme(root, "Clear_Light", "MacOS")


def test_unchanged_name_is_refused(root: Path) -> None:
    with pytest.raises(ValueError):
        rename_theme(root, "Clear_Light", "Clear_Light")


def test_validate_theme_name_trims() -> None:
    assert validate_theme_name("  MyTheme ") == "MyTheme"
