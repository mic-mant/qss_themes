# qss_themes

Nine curated Qt Style Sheets (QSS), normalized into self-contained theme
directories, with a small Python API and a live visual editor.

The stylesheets come from
[hammam999/Enhanced-Qt-StyleSheets-Collection](https://github.com/hammam999/Enhanced-Qt-StyleSheets-Collection),
an enhanced collection built on the original
[GTRONICK/QSS](https://github.com/GTRONICK/QSS) by Jaime A. Quiroga P.
Both are MIT licensed; see [themes/README.md](themes/README.md) for per-theme
provenance, checksums and attribution.

## Layout

```
themes/                  one directory per theme, self-contained
  <Name>/
    <Name>.qss           standardized stylesheet (comments stripped, LF)
    icons/svg/*.svg      only the icons that stylesheet references, colors baked
    meta.json            provenance: upstream path, sha256, assets, palette
qss_themes/              package: Theme, ThemeRegistry, loader
qss_theme_editor/        package: visual QSS editor with live preview
tests/                   pytest suite (data, API, editor)
scripts/standardize.py   phase 3 normalizer (--check to verify only)
```

## Install

```bash
python -m venv .venv
source .venv/Scripts/activate   # Windows: .venv\Scripts\activate
pip install -e ".[editor,dev]"
```

The theme files need no dependencies; `editor` pulls in PySide6 and `dev` adds
pytest.

## API

```python
from qss_themes import ThemeRegistry

registry = ThemeRegistry()        # the bundled themes
registry.names()                  # ('AMOLED', 'Aqua', ...)
theme = registry["MacOS"]         # name or slug, case-insensitive

theme.qss                         # stylesheet with absolute url() paths
theme.apply()                     # QApplication.instance().setStyleSheet(...)
theme.apply(my_widget)            # or a single widget
theme.icon("checkbox-checked")    # Path to a baked SVG
theme.save("macos.qss")           # export the on-disk stylesheet
```

`ThemeRegistry(root)` loads any directory of theme folders, `QSS_THEMES_DIR`
overrides the default root, and `load_theme(path)` opens a single theme.
Unknown names raise `ThemeNotFoundError`; `get()` returns `None` instead.
Themes keep their file text in `theme.stylesheet` (relative urls) and expose
provenance through `theme.meta`, `theme.license`, `theme.duplicate_of` and
`theme.icons`.

Renaming is available from Python too, and updates every reference:

```python
registry.rename("ManjaroMix", "Manjaro")      # directory, .qss, header, meta
rename_theme(root, "Aqua", "AquaFresh")      # same, without a registry
registry.save("MacOS", edited_qss)            # write in place + refresh checksum
```

Applying a theme needs a Qt binding (PySide6, PyQt6 or PyQt5); the editor extra
installs PySide6.

## Editor

```bash
qss-theme-editor                        # or: python -m qss_theme_editor
qss-theme-editor --theme ManjaroMix     # start on a given theme (name or slug)
qss-theme-editor --themes-dir themez    # browse another directory of themes
```

Left: every bundled theme. Middle: two tabs. Right: a gallery of real widgets
(buttons, inputs, tabs, table, list, text area, progress bar) that repaints
250 ms after the stylesheet changes. `url()` paths are resolved against the open
theme, so icons keep working while you edit.

**Designer tab** (default) — no hand-written QSS needed:

1. pick a component (every widget class the theme styles, e.g. `QPushButton`, 25
   of them in MacOS), showing a sample rendered with the theme;
2. pick the rule/state (`QPushButton:hover`, `QCheckBox::indicator:checked`, …) —
   every state is its own rule, and the **Find** box searches all of them, so a
   magenta `border-bottom-color` that only shows on hover is one query away;
3. edit its parameters: a colour swatch + picker for colours, **width/style/
   colour controls for `border`-style shorthands** (`1px solid #FF00FF` is three
   controls, not one text box), spin boxes for lengths, combo boxes for
   keywords, an icon picker for `image: url(...)`, a plain field for anything
   else (gradients, multi-value shorthands);
4. press **Commit changes** — only the edited values are patched into the theme
   file, so formatting and untouched rules stay byte-identical; the theme on disk
   is updated and the preview on the right refreshes immediately.

Edits stay pending (the button counts them) until you commit or discard them.
The **Stylesheet** tab holds the full source, still editable by hand; changes
there refresh the designer.

**Rename theme…** renames the theme on disk: directory, `.qss` file, attribution
header, `meta.json` (name, slug, stylesheet, upstream path/url, checksum) and any
`duplicate_of` pointing at it.

| Action | Shortcut |
| --- | --- |
| Save the theme in place (writes `<Theme>.qss` + meta checksum) | `Ctrl+S` |
| Export a copy of the stylesheet elsewhere | `Ctrl+Shift+S` |
| Reload the theme from disk | `F5` / `Ctrl+R` |

**Commit writes the theme.** *Commit changes* patches only the edited values into
`themes/<Theme>/<Theme>.qss`, refreshes `meta.json` and updates the preview, so
the change is on disk as soon as you press it. `Ctrl+S` saves again after editing
the Stylesheet tab by hand, `Ctrl+Shift+S` exports a standalone copy, and closing
with unsaved edits asks whether to save.

QSS fails silently in Qt, so the status bar reports the structural problems it
can detect (unbalanced braces or parentheses) instead of pretending the theme
applied.

## Tests

```bash
pytest
```

98 tests: theme data integrity (metadata, assets, baked SVG colours, url
resolution), the API (registry, rewriting, export, rename, in-place save), the
QSS document model (offsets, patching, component grouping), the designer
(colour, icon and border controls, property finder, pending/commit) and the
editor (selecting a theme, debounced preview, save/reopen, reload, validation,
rename). The suite adapts to whatever themes
are in `themes/`, so renames and redesigns do not break it. Qt runs with
`QT_QPA_PLATFORM=offscreen` from `tests/conftest.py`, so no display is needed.

## Themes

`AMOLED`, `Aqua`, `ConsoleStyle`, `ElegantDark`, `MacOS`, `ManjaroMix`,
`MaterialDark`, `NeonButtons`, `Ubuntu`.

Upstream ships the same stylesheet content as both `ManjaroMix.qss` and
`MaterialDark.qss`; `themes/MaterialDark/meta.json` records
`"duplicate_of": "ManjaroMix"`. After standardization the two files differ
only in the attribution header.

## Standardization

```bash
python scripts/standardize.py          # rewrite themes/ in place
python scripts/standardize.py --check  # exit 1 if not normalized
```

Comments are stripped in favour of one canonical header, whitespace is
normalized to LF/four spaces, and the SVG icons get a concrete colour instead
of `currentColor` (which Qt paints black). Details and the per-theme palette:
[themes/README.md](themes/README.md).

## Status

- [x] Repository setup: `pyproject.toml`, package skeleton, `.gitignore`
- [x] Theme collection: 9 stylesheets downloaded and normalized
- [x] Standardization: comment cleanup, SVG resolution
- [x] API package: `Theme`, `ThemeRegistry`, loader
- [x] Visual editor: QSS editor with live preview
- [x] Tests: editor works, API applies styles
