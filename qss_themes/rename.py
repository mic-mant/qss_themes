"""Rename a theme on disk, keeping every file and reference consistent.

Renaming touches:

* the theme directory and its stylesheet file name;
* the attribution header inside the stylesheet;
* ``meta.json``: ``name``, ``slug``, ``stylesheet``, the upstream path/url and
  the checksum/size (the stylesheet changed);
* other themes' ``duplicate_of`` fields that pointed at the old name.

Asset references are relative to the theme directory, so they need no change.
The new directory is built next to the old one and only swapped in when it is
complete, so an interrupted rename leaves the original theme readable.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path

from .persist import remove_tree, write_json_atomic, write_text_atomic

__all__ = ["rename_theme", "validate_theme_name", "NAME_PATTERN"]

# Directory names of the bundled themes are CamelCase identifiers.
NAME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")


def validate_theme_name(name: str) -> str:
    """Return ``name`` stripped, or raise ``ValueError`` when unusable."""
    candidate = name.strip()
    if not candidate:
        raise ValueError("theme name cannot be empty")
    if not NAME_PATTERN.match(candidate):
        raise ValueError(
            "theme names must start with a letter and contain only letters, "
            f"digits, '_' or '-' (got {name!r})"
        )
    return candidate


def _rewrite_header(text: str, old: str, new: str) -> str:
    """Rename the theme inside the canonical header comment only."""
    header_end = text.find("*/")
    if not text.lstrip().startswith("/*") or header_end == -1:
        return text
    header, rest = text[:header_end], text[header_end:]
    header = header.replace(f"/* {old} - ", f"/* {new} - ", 1)
    header = header.replace(f"({old}.qss)", f"({new}.qss)", 1)
    return header + rest


def _prepare_staging(
    staging: Path, old_name: str, new_name: str, meta: dict, stylesheet_name: str
) -> None:
    """Build the renamed theme inside ``staging``; touch nothing outside it."""
    qss_path = staging / stylesheet_name
    if not qss_path.is_file():
        raise FileNotFoundError(f"theme {old_name}: stylesheet not found: {qss_path}")
    target_qss = staging / f"{new_name}.qss"
    if qss_path != target_qss:
        qss_path.rename(target_qss)

    text = _rewrite_header(target_qss.read_text(encoding="utf-8"), old_name, new_name)
    write_text_atomic(target_qss, text)

    meta["name"] = new_name
    meta["slug"] = new_name.lower()
    meta["stylesheet"] = target_qss.name
    data = target_qss.read_bytes()
    meta["sha256"] = hashlib.sha256(data).hexdigest()
    meta["bytes"] = len(data)
    upstream = meta.get("upstream")
    if isinstance(upstream, dict):
        upstream["path"] = f"{new_name}.qss"
        url = str(upstream.get("url") or "")
        if url.endswith(f"{old_name}.qss"):
            upstream["url"] = url[: -len(f"{old_name}.qss")] + f"{new_name}.qss"
    write_json_atomic(staging / "meta.json", meta)


def rename_theme(root: str | Path, old: str, new: str) -> Path:
    """Rename theme ``old`` to ``new`` under ``root``; return the new directory."""
    root_path = Path(root)
    old_name = validate_theme_name(old)
    new_name = validate_theme_name(new)
    if old_name == new_name:
        raise ValueError(f"theme is already called {old_name!r}")

    old_dir = root_path / old_name
    new_dir = root_path / new_name
    if not old_dir.is_dir():
        raise FileNotFoundError(f"no such theme directory: {old_dir}")
    if new_dir.exists():
        raise FileExistsError(
            f"{new_dir} already exists; on Windows a case-only rename also "
            "lands here, rename via a temporary name instead"
        )

    meta_path = old_dir / "meta.json"
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"not a theme directory (no meta.json): {old_dir}") from exc

    stylesheet_name = str(meta.get("stylesheet") or f"{old_name}.qss")

    staging = root_path / f".{new_name}.rename-tmp"
    backup = root_path / f".{old_name}.rename-backup"
    for leftover in (staging, backup):
        if leftover.exists():
            raise FileExistsError(f"leftover from an earlier rename: {leftover}")

    shutil.copytree(old_dir, staging)
    try:
        _prepare_staging(staging, old_name, new_name, meta, stylesheet_name)
    except BaseException:
        remove_tree(staging)
        raise

    try:
        old_dir.rename(backup)
        try:
            staging.rename(new_dir)
        except BaseException:
            backup.rename(old_dir)
            raise
    except BaseException:
        remove_tree(staging)
        raise
    remove_tree(backup)

    for other in sorted(root_path.iterdir()):
        if other == new_dir or not (other / "meta.json").is_file():
            continue
        other_meta_path = other / "meta.json"
        try:
            other_meta = json.loads(other_meta_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if other_meta.get("duplicate_of") == old_name:
            other_meta["duplicate_of"] = new_name
            write_json_atomic(other_meta_path, other_meta)

    return new_dir
