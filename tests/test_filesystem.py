"""The editor's filesystem boundary: reject bad roots, keep writes whole."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from qss_themes import ThemeRegistry
from qss_themes import persist, rename
from qss_theme_editor.app import validate_export_target

THEMES = Path(__file__).resolve().parent.parent / "themes"


@pytest.fixture()
def root(tmp_path: Path) -> Path:
    target = tmp_path / "themes"
    shutil.copytree(THEMES, target)
    return target


def test_missing_root_is_rejected_before_any_write(tmp_path: Path) -> None:
    missing = tmp_path / "nope"
    with pytest.raises(FileNotFoundError):
        ThemeRegistry(missing)
    assert not missing.exists()


def test_a_file_as_root_is_rejected(tmp_path: Path) -> None:
    target = tmp_path / "themes.txt"
    target.write_text("not a folder", encoding="utf-8")
    with pytest.raises(NotADirectoryError):
        ThemeRegistry(target)


def test_save_keeps_the_old_file_when_the_write_fails(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    registry = ThemeRegistry(root)
    theme = next(iter(registry))
    before = theme.stylesheet_path.read_bytes()

    def broken_replace(source: str, target: str) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(persist.os, "replace", broken_replace)
    with pytest.raises(OSError, match="could not save theme"):
        registry.save(theme.name, theme.stylesheet + "\nQToolBox { color: #abcdef; }\n")

    assert theme.stylesheet_path.read_bytes() == before
    assert not list(theme.directory.glob("*.tmp"))


def test_interrupted_rename_leaves_the_original_readable(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken_prepare(*_args, **_kwargs) -> None:
        raise OSError("interrupted")

    monkeypatch.setattr(rename, "_prepare_staging", broken_prepare)
    with pytest.raises(OSError, match="interrupted"):
        rename.rename_theme(root, "Clear_Light", "AquaFresh")

    assert (root / "Clear_Light" / "Clear_Light.qss").is_file()
    assert "Clear_Light" in ThemeRegistry(root)
    assert not any(path.name.startswith(".") for path in root.iterdir())


def test_rename_leaves_no_staging_folders(root: Path) -> None:
    rename.rename_theme(root, "Clear_Light", "AquaFresh")

    meta = json.loads((root / "AquaFresh" / "meta.json").read_text(encoding="utf-8"))
    assert meta["name"] == "AquaFresh"
    assert not (root / "Clear_Light").exists()
    assert not any(path.name.startswith(".") for path in root.iterdir())


def test_export_target_must_be_outside_the_themes_folder(root: Path) -> None:
    with pytest.raises(ValueError, match="outside the themes directory"):
        validate_export_target(root, root)
    with pytest.raises(ValueError, match="outside the themes directory"):
        validate_export_target(root / "sub", root)

    assert validate_export_target(root.parent / "exported", root).name == "exported"


def test_export_target_must_be_a_folder(tmp_path: Path) -> None:
    blocked = tmp_path / "file.txt"
    blocked.write_text("x", encoding="utf-8")
    with pytest.raises(NotADirectoryError):
        validate_export_target(blocked, tmp_path / "themes")


def test_atomic_write_replaces_the_file(tmp_path: Path) -> None:
    target = tmp_path / "theme.qss"
    target.write_text("old\n", encoding="utf-8")

    persist.write_text_atomic(target, "new\n")

    assert target.read_text(encoding="utf-8") == "new\n"
    assert not list(tmp_path.glob("*.tmp"))
