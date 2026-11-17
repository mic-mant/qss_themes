"""The :class:`ThemeRegistry` collection."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

from . import loader
from .theme import Theme

__all__ = ["ThemeRegistry", "ThemeNotFoundError"]


class ThemeNotFoundError(LookupError):
    """Raised when a theme name is not in the registry."""


class ThemeRegistry:
    """A directory of themes, loaded on construction.

    Lookups accept the display name or the slug, case-insensitively, so both
    ``registry["MacOS"]`` and ``registry.get("macos")`` work.
    """

    def __init__(self, root: str | Path | None = None, *, strict: bool = True) -> None:
        self._root = Path(root) if root is not None else loader.default_theme_root()
        self._strict = strict
        self._themes: dict[str, Theme] = {}
        self._keys: dict[str, str] = {}
        self.refresh()

    # -- loading --------------------------------------------------------------

    def refresh(self) -> None:
        """Re-scan the root directory, replacing the loaded themes."""
        themes: dict[str, Theme] = {}
        keys: dict[str, str] = {}
        for directory in loader.iter_theme_dirs(self._root):
            theme = Theme.load(directory, strict=self._strict)
            if theme.name in themes:
                raise ValueError(f"duplicate theme name {theme.name!r} in {self._root}")
            themes[theme.name] = theme
            for key in (theme.name, theme.slug):
                keys.setdefault(key.strip().lower(), theme.name)
        self._themes = themes
        self._keys = keys

    def save(self, name: str, stylesheet: str) -> Theme:
        """Write ``stylesheet`` into the theme on disk, then reload it.

        Updates ``meta.json`` (``sha256``, ``bytes``) and returns the fresh theme,
        so the change survives reopening the editor.
        """
        from .persist import save_stylesheet

        theme = self.require(name)
        save_stylesheet(theme.directory, stylesheet)
        self.refresh()
        return self.require(theme.name)

    def rename(self, old: str, new: str) -> Theme:
        """Rename a theme on disk, then reload the registry.

        Renames the directory and stylesheet, rewrites the attribution header,
        updates ``meta.json`` and fixes other themes' ``duplicate_of``.
        """
        from .rename import rename_theme

        theme = self.require(old)
        rename_theme(self._root, theme.name, new)
        self.refresh()
        return self.require(new)

    # -- access ---------------------------------------------------------------

    @property
    def root(self) -> Path:
        """Directory the themes were loaded from."""
        return self._root

    def names(self) -> tuple[str, ...]:
        """Theme names, in directory order."""
        return tuple(self._themes)

    def themes(self) -> tuple[Theme, ...]:
        """All themes, in directory order."""
        return tuple(self._themes.values())

    def get(self, name: str, default: Theme | None = None) -> Theme | None:
        """Look up by name or slug; return ``default`` when unknown."""
        key = str(name).strip().lower()
        found = self._keys.get(key)
        if found is None:
            return default
        return self._themes[found]

    def require(self, name: str) -> Theme:
        """Look up by name or slug, raising :class:`ThemeNotFoundError`."""
        theme = self.get(name)
        if theme is None:
            available = ", ".join(self.names()) or "none"
            raise ThemeNotFoundError(f"unknown theme {name!r}; available: {available}")
        return theme

    # -- dunder ---------------------------------------------------------------

    def __getitem__(self, name: str) -> Theme:
        return self.require(name)

    def __iter__(self) -> Iterator[Theme]:
        return iter(self._themes.values())

    def __len__(self) -> int:
        return len(self._themes)

    def __contains__(self, name: object) -> bool:
        return isinstance(name, str) and self.get(name) is not None

    def __repr__(self) -> str:
        return f"<ThemeRegistry root={str(self._root)!r} themes={len(self)}>"
