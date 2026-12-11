"""Discovery, reading and ``url()`` resolution for theme directories.

A theme directory looks like::

    <Theme>/
      <Theme>.qss
      icons/svg/*.svg
      meta.json

This module knows how to find those directories, read them, and turn the
stylesheet's relative ``url(...)`` references into absolute paths (Qt resolves
relative ``url()`` paths against the process working directory, not against the
``.qss`` file).
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Iterator

__all__ = [
    "ENV_VAR",
    "default_theme_root",
    "validate_theme_root",
    "discover_themes",
    "is_theme_dir",
    "iter_theme_dirs",
    "read_meta",
    "read_stylesheet",
    "rewrite_urls",
    "check_assets",
    "load_theme",
    "load_registry",
]

ENV_VAR = "QSS_THEMES_DIR"

URL_RE = re.compile(r"url\(\s*(['\"]?)([^)'\"]+)\1\s*\)", re.IGNORECASE)
# Things that are not paths on disk and must be left alone.
NON_FILE_PREFIXES = ("data:", "http:", "https:", ":/", "qrc:", "file:")


def default_theme_root() -> Path:
    """Locate the bundled themes directory.

    Order: ``$QSS_THEMES_DIR``, the ``themes`` folder shipped inside the
    installed package, then the repository's top-level ``themes`` folder.
    """
    env = os.environ.get(ENV_VAR)
    if env:
        root = Path(env).expanduser()
        if not root.is_dir():
            raise FileNotFoundError(f"{ENV_VAR} points to a missing directory: {root}")
        return validate_theme_root(root)

    here = Path(__file__).resolve()
    for candidate in (here.parent / "themes", here.parent.parent / "themes"):
        if candidate.is_dir():
            return candidate
    raise FileNotFoundError(
        "cannot locate the bundled themes directory; pass root=..., "
        f"or set {ENV_VAR} to a directory of theme folders"
    )


def validate_theme_root(root: str | Path) -> Path:
    """Return ``root`` as a readable directory, or raise before any write.

    The editor uses this for ``--themes-dir`` and ``QSS_THEMES_DIR``: a missing
    path, a file, or a folder we cannot list must fail loudly instead of
    silently editing an empty set of themes.
    """
    path = Path(root).expanduser()
    if not path.exists():
        raise FileNotFoundError(f"themes root does not exist: {path}")
    if not path.is_dir():
        raise NotADirectoryError(f"themes root is not a directory: {path}")
    try:
        next(path.iterdir(), None)
    except PermissionError as exc:
        raise PermissionError(f"cannot read the themes root: {path}") from exc
    return path


def is_theme_dir(path: str | Path) -> bool:
    """True when ``path`` is a directory holding a ``meta.json``."""
    candidate = Path(path)
    if candidate.name.startswith("."):
        return False  # staging folders of an interrupted rename
    return candidate.is_dir() and (candidate / "meta.json").is_file()


def iter_theme_dirs(root: str | Path) -> Iterator[Path]:
    """Yield every theme directory under ``root``, sorted by name."""
    root_path = Path(root)
    if not root_path.exists():
        raise FileNotFoundError(f"themes root does not exist: {root_path}")
    if not root_path.is_dir():
        raise NotADirectoryError(f"themes root is not a directory: {root_path}")
    yield from sorted(
        (p for p in root_path.iterdir() if is_theme_dir(p)), key=lambda p: p.name.lower()
    )


def discover_themes(root: str | Path) -> tuple[Path, ...]:
    """Return the theme directories under ``root`` as a tuple."""
    return tuple(iter_theme_dirs(root))


def read_meta(directory: str | Path) -> dict[str, Any]:
    """Read ``meta.json`` from a theme directory."""
    import json

    path = Path(directory) / "meta.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"not a theme directory (no meta.json): {Path(directory)}") from exc


def read_stylesheet(directory: str | Path) -> str:
    """Read the theme's stylesheet, as written on disk (relative urls)."""
    theme_dir = Path(directory)
    meta = read_meta(theme_dir)
    name = meta.get("stylesheet") or f"{theme_dir.name}.qss"
    path = theme_dir / name
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"theme {theme_dir.name}: stylesheet not found: {path}") from exc


def asset_refs(qss: str) -> tuple[str, ...]:
    """Return the on-disk ``url(...)`` targets in ``qss``, de-duplicated."""
    refs: list[str] = []
    for match in URL_RE.finditer(qss):
        ref = match.group(2).strip()
        if ref.lower().startswith(NON_FILE_PREFIXES) or ref in refs:
            continue
        refs.append(ref)
    return tuple(refs)


def rewrite_urls(qss: str, base_dir: str | Path, *, strict: bool = True) -> str:
    """Rewrite relative ``url(...)`` references to absolute, quoted paths.

    Non-file targets (``data:``, ``:/``, ``http:`` ...) are left untouched.
    With ``strict`` a reference that does not exist next to ``base_dir`` raises
    ``FileNotFoundError`` instead of producing a stylesheet with dead icons.
    """
    base = Path(base_dir)

    def replace(match: re.Match[str]) -> str:
        ref = match.group(2).strip()
        if ref.lower().startswith(NON_FILE_PREFIXES):
            return match.group(0)
        target = (base / ref).resolve()
        if strict and not target.is_file():
            raise FileNotFoundError(f"referenced asset missing: {target}")
        return f'url("{target.as_posix()}")'

    return URL_RE.sub(replace, qss)


def check_assets(directory: str | Path) -> tuple[str, ...]:
    """Return the ``url(...)`` references whose asset is missing on disk."""
    theme_dir = Path(directory)
    missing = []
    for ref in asset_refs(read_stylesheet(theme_dir)):
        if not (theme_dir / ref).is_file():
            missing.append(ref)
    return tuple(missing)


def load_theme(directory: str | Path, *, strict: bool = True) -> "Theme":  # noqa: F821
    """Load a single theme directory into a :class:`qss_themes.Theme`."""
    from .theme import Theme

    return Theme.load(directory, strict=strict)


def load_registry(root: str | Path | None = None, *, strict: bool = True) -> "ThemeRegistry":  # noqa: F821
    """Load a directory of themes into a :class:`qss_themes.ThemeRegistry`."""
    from .registry import ThemeRegistry

    return ThemeRegistry(root, strict=strict)
