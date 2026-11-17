"""The :class:`Theme` value object."""

from __future__ import annotations

import importlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from . import loader

__all__ = ["Theme"]


def _widgets_module():
    """Import a Qt bindings module, preferring PySide6."""
    for module_name in ("PySide6.QtWidgets", "PyQt6.QtWidgets", "PyQt5.QtWidgets"):
        try:
            return importlib.import_module(module_name)
        except ImportError:  # pragma: no cover - depends on the environment
            continue
    raise ImportError(
        "applying a theme needs a Qt binding; install PySide6 with "
        "`pip install -e \".[editor]\"` or `pip install PySide6`"
    )


@dataclass(frozen=True)
class Theme:
    """One bundled Qt Style Sheet and its metadata.

    ``stylesheet`` is the file as written on disk (relative ``url()`` paths);
    ``qss`` is the same stylesheet with those paths made absolute, ready to hand
    to ``QWidget.setStyleSheet``.
    """

    name: str
    slug: str
    directory: Path
    stylesheet: str
    qss: str
    meta: Mapping[str, Any] = field(default_factory=dict, repr=False)

    # -- construction ---------------------------------------------------------

    @classmethod
    def load(cls, directory: str | Path, *, strict: bool = True) -> "Theme":
        """Read a theme directory (``<Name>.qss`` + ``meta.json`` + assets)."""
        theme_dir = Path(directory)
        meta = loader.read_meta(theme_dir)
        stylesheet = loader.read_stylesheet(theme_dir)
        return cls(
            name=str(meta.get("name") or theme_dir.name),
            slug=str(meta.get("slug") or theme_dir.name.lower()),
            directory=theme_dir,
            stylesheet=stylesheet,
            qss=loader.rewrite_urls(stylesheet, theme_dir, strict=strict),
            meta=meta,
        )

    # -- metadata -------------------------------------------------------------

    @property
    def stylesheet_path(self) -> Path:
        return self.directory / str(self.meta.get("stylesheet") or f"{self.name}.qss")

    @property
    def palette(self) -> Mapping[str, str] | None:
        """Baked icon colours (``{"icon": ..., "inner": ...}``) or ``None``."""
        palette = self.meta.get("palette")
        return dict(palette) if isinstance(palette, Mapping) else None

    @property
    def license(self) -> str:
        return str(self.meta.get("license") or "unknown")

    @property
    def duplicate_of(self) -> str | None:
        value = self.meta.get("duplicate_of")
        return str(value) if value else None

    @property
    def upstream(self) -> Mapping[str, Any]:
        upstream = self.meta.get("upstream")
        return dict(upstream) if isinstance(upstream, Mapping) else {}

    @property
    def assets(self) -> tuple[Path, ...]:
        return tuple(self.directory / str(ref) for ref in self.meta.get("assets") or ())

    @property
    def icons(self) -> dict[str, Path]:
        """Icon name (file stem) -> path, for every ``.svg`` in the theme."""
        return {
            path.stem: path
            for path in sorted(self.assets)
            if path.suffix.lower() == ".svg"
        }

    def icon(self, name: str) -> Path:
        """Path of one icon by stem, e.g. ``theme.icon("checkbox-checked")``."""
        try:
            return self.icons[name]
        except KeyError:
            available = ", ".join(sorted(self.icons)) or "none"
            raise KeyError(f"{self.name} has no icon {name!r}; available: {available}") from None

    @property
    def colour(self) -> str:
        """The theme's baked icon colour, or the QSS-independent default."""
        palette = self.palette or {}
        return str(palette.get("icon") or "#000000")

    # -- use ------------------------------------------------------------------

    def save(self, path: str | Path) -> Path:
        """Write the on-disk stylesheet (relative urls) to ``path``."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(self.stylesheet)
        return target

    def apply(self, target: Any = None) -> Any:
        """Apply the theme to ``target`` (default: the running ``QApplication``).

        Returns the object that received the stylesheet.
        """
        widgets = _widgets_module()
        if target is None:
            target = widgets.QApplication.instance()
            if target is None:
                raise RuntimeError(
                    "no QApplication instance; create one before applying a theme "
                    "or pass a widget"
                )
        target.setStyleSheet(self.qss)
        return target

    def __str__(self) -> str:
        return self.name
