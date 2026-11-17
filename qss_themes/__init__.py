"""Qt Style Sheets collection: nine normalized themes plus a small API.

    >>> from qss_themes import ThemeRegistry
    >>> registry = ThemeRegistry()
    >>> theme = registry["MacOS"]
    >>> theme.apply()          # doctest: +SKIP  (needs a QApplication)
"""

from .persist import save_stylesheet
from .loader import (
    ENV_VAR,
    check_assets,
    default_theme_root,
    discover_themes,
    load_registry,
    load_theme,
    rewrite_urls,
)
from .registry import ThemeNotFoundError, ThemeRegistry
from .rename import rename_theme, validate_theme_name
from .theme import Theme

__version__ = "0.1.0"

__all__ = [
    "ENV_VAR",
    "Theme",
    "ThemeNotFoundError",
    "ThemeRegistry",
    "__version__",
    "check_assets",
    "default_theme_root",
    "discover_themes",
    "load_registry",
    "load_theme",
    "rename_theme",
    "rewrite_urls",
    "save_stylesheet",
    "validate_theme_name",
]
