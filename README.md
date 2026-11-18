# qss_themes

Qt Style Sheets (QSS) normalized into self-contained theme directories, with a
small Python API and a live visual editor: eight curated stylesheets plus three
extracted from the PySide apps they are meant for.

The curated stylesheets come from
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
scripts/complete_themes.py  fills a theme's missing component rules (--check)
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

Left: every bundled theme. Middle: two tabs. Right: a component gallery, laid
out in cards and repainted 250 ms after the stylesheet changes. Every class a
theme styles is represented — buttons, toggles, text, values, selectors, tabs,
containers, lists/trees, tables, date & time, a small `QMainWindow` with menu
bar, tool bar, dock and status bar, dialogs, file/colour dialogs and feedback.
States that interaction cannot reach (disabled, checked, partial, selected,
busy) are shown next to the normal one, so a screenshot covers the whole sheet;
`:hover`, `:pressed`, `:focus` and open-menu rules appear as soon as you use
the samples. The gallery reflows between two columns and one as the pane is
resized, which also makes it a ready source for the README screenshots. `url()` paths are resolved against the open
theme, so icons keep working while you edit.

**Designer tab** (default) — no hand-written QSS needed:

1. pick a component (every widget class the theme styles, e.g. `QPushButton`, 25
   of them in MacOS), showing a sample rendered with the theme;
2. pick the rule/state (`QPushButton:hover`, `QCheckBox::indicator:checked`, …) —
   every state is its own rule, and the **Find** box searches all of them, so a
   magenta `border-bottom-color` that only shows on hover is one query away;
3. edit its parameters: a colour swatch + picker for colours, **width/style/
   colour controls for `border`-style shorthands** (`1px solid #FF00FF` is three
   controls, not one text box) where the colour can be an `rgb()`/`rgba()` call
   or a whole gradient (`2px solid qlineargradient(...)` switches the colour part
   to the gradient editor, with a `Colour | Gradient` toggle either way),
   **a gradient editor for `qlineargradient(...)`**
   — a live strip, a square canvas whose two handles you drag to set the
   direction, one colour stop per row with its position, add/remove stop, and
   the raw value underneath to paste one in — spin boxes for lengths, combo
   boxes for keywords, an icon picker for `image: url(...)`, a plain field for
   anything else (radial gradients, multi-value shorthands);
4. watch it live: every field you touch is applied to the component sample at
   once and to the gallery on the right within a quarter of a second, **before
   any commit** — that is how you judge a colour, a gradient or a border;
5. press **Commit changes** — only the edited values are patched into the theme
   file, so formatting and untouched rules stay byte-identical; the theme on disk
   is updated and the preview on the right refreshes immediately.

Edits stay pending (the button counts them) until you commit or discard them;
both previews always show the pending text, the file only changes on commit.
The **Stylesheet** tab holds the full source, still editable by hand; changes
there refresh the designer.

The toolbar groups the file actions into two menus:

- **Library** — *Reload from disk* re-reads the open theme, dropping edits; *Export
  all themes…* asks for a folder and copies every theme into it as
  `<folder>/<Theme>/<Theme>.qss` plus `meta.json` and its icons, so the export can
  be dropped back into a themes directory. The open theme is exported with the
  text in the editor, unsaved edits included.
- **Theme** — *Create new…*, then *Save*, *Rename…* and *Export copy…*.

*Create new…* asks for a name and writes `themes/<Name>/<Name>.qss` from the
neutral starter stylesheet (`qss_theme_editor/starter.py`), which already has a
rule for all 50 supported components — so a brand-new theme starts complete and
nothing falls back to the platform look while you edit it.

**Rename…** renames the theme on disk: directory, `.qss` file, attribution
header, `meta.json` (name, slug, stylesheet, upstream path/url, checksum) and any
`duplicate_of` pointing at it.

| Action | Where | Shortcut |
| --- | --- | --- |
| Create a theme from the starter | Theme | `Ctrl+N` |
| Save the theme in place (writes `<Theme>.qss` + meta checksum) | Theme | `Ctrl+S` |
| Export a copy of the stylesheet elsewhere | Theme | `Ctrl+Shift+S` |
| Export every theme into a folder | Library | — |
| Reload the theme from disk | Library | `F5` / `Ctrl+R` |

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

135 tests: theme data integrity (metadata, assets, baked SVG colours, url
resolution), the API (registry, rewriting, export, rename, in-place save), the
QSS document model (offsets, patching, component grouping), the designer
(colour, icon, border and gradient controls, property finder, pending/commit, a real
sample for every class any theme styles) and the editor (selecting a theme,
debounced preview, save/reopen, reload, validation, rename). The suite adapts to whatever themes
are in `themes/`, so renames and redesigns do not break it. Qt runs with
`QT_QPA_PLATFORM=offscreen` from `tests/conftest.py`, so no display is needed.

## Themes

`Aqua`, `ConsoleStyle`, `CorporateDark`, `ElegantDark`, `MacOS`, `ManjaroMix`,
`musicLO_1`, `NeonButtons`, `SublimeDark`, `Ubuntu`, `the_space`.

`CorporateDark` and `SublimeDark` are the JSON themes of
`video_barcode_gen`; `musicLO_1` is the inline `DARK_THEME_STYLESHEET` of
`musicLO`. They are Apache-2.0, and `scripts/standardize.py` leaves them
alone because their attribution is their own.

Every theme styles the same component classes, so switching themes never
leaves a widget on the platform look:

```bash
python scripts/complete_themes.py          # append the rules a theme is missing
python scripts/complete_themes.py --check  # exit 1 while any theme has a gap
```

The appended rules are generated from the theme's own palette (base, panel,
field, text, border, accent, inferred from the rules it already has), so a
partial stylesheet such as `NeonButtons` grows into a full skin instead of a
mismatched one.

A class counts as supported only when the theme has a plain base rule for it:
a sheet that styles just `QLabel#title` still leaves every other label on the
platform palette. Sub-control rules (`::tab`, `::handle`, `::section`,
`::indicator`, `::pane`, `::chunk`) always come with their base rule, which is
what removes the platform-coloured holes inside tabs, scroll areas and headers.

The same script appends a second block for the parts Qt paints from the widget
palette even when the widget itself is styled: progress chunks, item-view
selection and alternating rows, LCD backgrounds, checkbox and radio
indicators, the default-button frame, focus rings. Those rules go *after* the
theme's own rules, because there they have to beat a rule that only half covers
the widget. `--check` reports both kinds of gap, and a test renders the gallery
twice with two different `QPalette`s to make sure no card still borrows a system
colour.

The Windows 11 style needs two more rules than the other styles: it paints the
current row with `QPalette::Accent` and adds a 2 px accent bar beside the branch
of the current tree row, ignoring `selection-background-color` in both cases.
The appended `::item:selected` and `::branch:selected` backgrounds take that
painting back, which is why a theme with an accent that is not its own selection
colour (`Aqua`, `the_space`) no longer shows the desktop green.

The same style underlines a focused text field with that accent when the field
has no frame of its own, so `QLineEdit`, `QTextEdit`, `QPlainTextEdit`, the spin
and date editors and both combo boxes get a 1 px frame in the theme's border
colour when they are missing one. A theme that already frames its fields keeps
its own border and padding.

Two parts cannot be fixed from a stylesheet: the label Qt draws over a progress
bar's filled part uses the palette's highlighted text, and some styles draw a
1 px base line under a tab bar (an app can turn it off with
`tab_bar.setDrawBase(False)`). Everything else follows the theme.

Upstream ships `ManjaroMix.qss` and `MaterialDark.qss` with the same rules: after
standardization the two only differed in the attribution header. The library
keeps one of them (`ManjaroMix`) so no two bundled themes are identical; a
`duplicate_of` entry in `meta.json` is still supported for themes that really do
share another theme's rules.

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
