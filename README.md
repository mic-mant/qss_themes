# qss_themes

Self-contained Qt Style Sheet (QSS) themes, a small Python API to load and edit
them, and a visual editor with a live preview. The library bundles fourteen
themes, four of them original: `Critical`, `Fox`, `Polychrome` and
`The_Viewport`.

## Theme previews

Every theme is rendered with the same miniature interface — a title row, tabs,
a search field, a combo box, buttons, toggles, a slider, a progress bar and a
list — on a 300 × 300 canvas, so the images compare directly. They are stored in
`docs/previews/` and the editor writes them again from *Library → Export theme
previews…*; `python scripts/make_previews.py` regenerates this folder from a
checkout.

| Clear_Light | Corporate_Blue | Critical | Dark_Night |
| :-: | :-: | :-: | :-: |
| ![Clear_Light](docs/previews/clear_light.png) | ![Corporate_Blue](docs/previews/corporate_blue.png) | ![Critical](docs/previews/critical.png) | ![Dark_Night](docs/previews/dark_night.png) |
| **Fox** | **Green_Accents** | **Grey** | **Lime_Neon** |
| ![Fox](docs/previews/fox.png) | ![Green_Accents](docs/previews/green_accents.png) | ![Grey](docs/previews/grey.png) | ![Lime_Neon](docs/previews/lime_neon.png) |
| **MacOS** | **Polychrome** | **Sublime** | **The_Space** |
| ![MacOS](docs/previews/macos.png) | ![Polychrome](docs/previews/polychrome.png) | ![Sublime](docs/previews/sublime.png) | ![The_Space](docs/previews/the_space.png) |
| **The_Viewport** | **Ubuntu** | | |
| ![The_Viewport](docs/previews/the_viewport.png) | ![Ubuntu](docs/previews/ubuntu.png) | | |

## Tech Stack & Architecture

- **Library**: Python package `qss_themes`, which provides theme loading,
  discovery, metadata and editing APIs.
- **Theme data**: self-contained QSS theme directories under `themes/`, each
  with a stylesheet, referenced SVG icons and metadata.
- **Editor**: the separate `qss_theme_editor` package provides the visual Qt
  editor and document model; PySide6 is installed through the optional `editor`
  dependency group.
- **Tests**: pytest and pytest-qt are installed through the optional `dev`
  dependency group.
- **Minimums**: Python 3.12, PySide6 6.7 and pytest 8.2, as specified by
  `pyproject.toml`.

## Install

```bash
python -m venv .venv
source .venv/Scripts/activate   # Windows: .venv\Scripts\activate
pip install -e ".[editor,dev]"
```

The theme files have no dependencies. The `editor` extra installs PySide6; `dev`
adds pytest and pytest-qt.

## Layout

```
themes/                     one directory per theme, self-contained
  <Name>/
    <Name>.qss              standardized stylesheet (comments stripped, LF)
    icons/svg/*.svg         only the icons that stylesheet references, colours baked
    meta.json               name, slug, assets, palette, sha256
qss_themes/                 package: Theme, ThemeRegistry, loader, in-place rename
qss_theme_editor/           package: visual QSS editor and document model
tests/                      pytest suite (theme data, API, document model, designer, editor)
scripts/standardize.py      normalizer, with --check for verification only
scripts/complete_themes.py  fills a theme's missing component rules, with --check
scripts/make_previews.py    renders the square theme previews in docs/previews/
scripts/uniform_metrics.py  aligns every theme's widget sizes and paddings with Ubuntu
docs/previews/*.png         one 300 x 300 thumbnail per theme, shown above
```

## Python API

```python
from qss_themes import ThemeRegistry

registry = ThemeRegistry()        # the bundled themes
registry.names()                  # ('Clear_Light', 'Corporate_Blue', ..., 'Ubuntu')
theme = registry["MacOS"]         # name or slug, case-insensitive

theme.qss                         # stylesheet with absolute url() paths
theme.apply()                     # QApplication.instance().setStyleSheet(...)
theme.apply(my_widget)            # or a single widget
theme.icon("checkbox-checked")    # Path to a baked SVG
theme.save("macos.qss")           # export the stylesheet on disk
```

`ThemeRegistry(root)` loads any directory of theme folders, `QSS_THEMES_DIR`
overrides the default root, and `load_theme(path)` opens a single theme. An
unknown name raises `ThemeNotFoundError`; `get()` returns `None` instead. Themes
keep their file text in `theme.stylesheet` (relative `url()` paths) and expose
their metadata through `theme.meta`, `theme.duplicate_of` and `theme.icons`.

Renaming and in-place edits update every reference:

```python
registry.rename("Green_Accents", "Manjaro")      # directory, .qss, header, meta
rename_theme(root, "Clear_Light", "AquaFresh")   # same, without a registry
registry.save("MacOS", edited_qss)           # write in place + refresh the checksum
```

Applying a theme needs a Qt binding (PySide6, PyQt6 or PyQt5).

## Downstream integration

The sibling Qt apps use this repository as a git submodule. They must not copy
stylesheets, icons or theme-loading code; use this sequence once, at start-up:

```python
import sys
from pathlib import Path

SUBMODULE = Path(__file__).resolve().parents[2] / "qss_themes"
if SUBMODULE.is_dir():
    sys.path.insert(0, str(SUBMODULE))

try:
    from qss_themes import ThemeRegistry
except ImportError:                      # submodule not checked out
    ThemeRegistry = None

DEFAULT_THEME = "Ubuntu"

def load_theme(root=None):
    """The preferred theme, any theme, or None to keep the platform style."""
    if ThemeRegistry is None:
        return None
    try:
        registry = ThemeRegistry(root, strict=False)
    except (FileNotFoundError, NotADirectoryError, ValueError):
        return None
    theme = registry.get(DEFAULT_THEME)
    return theme if theme is not None else next(iter(registry), None)

theme = load_theme()
if theme is not None:
    theme.apply()                        # after QApplication exists
```

- `strict=False` loads a theme directory even when a stylesheet references an
  icon it does not ship.
- `get()` returns `None` for an unknown name; `next(iter(registry), None)` is the
  fallback when the default theme was renamed or removed.
- A missing submodule, an empty folder or an import error gives `None`: the app
  runs with the platform style and does not crash. Do not add local copies.
- Apply the theme once, after `QApplication`; `theme.apply(widget)` styles a
  single widget instead.
- Keep `QSS_THEMES_DIR` for development builds that point at another checkout.

## Editor

```bash
qss-theme-editor                        # or: python -m qss_theme_editor
qss-theme-editor --theme Green_Accents     # start on a given theme (name or slug)
qss-theme-editor --themes-dir themez    # browse another directory of themes
```

A missing or unreadable `--themes-dir` stops the editor before it writes
anything. Saves replace the stylesheet and `meta.json` atomically, and a rename
builds the new theme first and swaps it in, so an interrupted save or rename
leaves the original theme readable.

The window has three panes. Left: every bundled theme. Middle: the **Designer**
and **Stylesheet** tabs. Right: a component gallery, laid out in cards and
repainted 250 ms after the stylesheet changes. Every class a theme styles has a
sample: buttons, toggles, text, values, selectors, tabs, containers, lists and
trees, tables, date and time widgets, a small `QMainWindow` with menu bar, tool
bar, dock and status bar, dialogs, file and colour dialogs, and feedback widgets.
States that interaction cannot reach (disabled, checked, partial, selected,
busy) appear next to the normal one, so a screenshot covers the whole sheet.
`:hover`, `:pressed`, `:focus` and open-menu rules appear as soon as the samples
are used. The gallery reflows from two columns to one as the pane is resized and
can be used directly as a source for screenshots. `url()` paths resolve against
 the open theme, so icons keep working while editing. Each card is named after
 its title and every sample takes its caption as its label, so a screen reader
 announces what each sample stands for.

### Designer tab (default)

No hand-written QSS is needed:

1. Pick a component (every widget class the theme styles, 50 in MacOS), with a
   sample rendered using the current theme.
2. Pick the rule or state (`QPushButton:hover`,
   `QCheckBox::indicator:checked`, …). Every state is its own rule and the
   **Find** box searches all of them, so a magenta `border-bottom-color` that
   only appears on hover is one query away.
3. Edit the parameters. A **type selector** lists only the kinds the property
   accepts (`Colour`, `Gradient`, `None`, `Number`, `Sides`, `Keyword`,
   `Border`, `Image`) and starts on the kind the theme already uses, so opening
   a theme never rewrites its notation. Choosing another kind converts the value
   and swaps the editor; choosing the original kind restores the exact text,
   because every kind keeps its own value. The controls for the selected kind
   are:
   - a colour swatch that opens the picker with an alpha channel, with no
     duplicate text field (the swatch tooltip shows the QSS value);
   - width/style/colour controls for `border` shorthands, where the colour can
     be `rgb()`, `rgba()` (alpha on the QSS 0–255 scale) or a whole gradient;
   - a gradient editor for `qlineargradient(...)`: a live strip, a square canvas
     with two draggable direction handles, one colour stop per row with its
     position, and add/remove stop;
   - a spin box for a single length, or four linked spin boxes for a one-to-four
     value shorthand (`padding`, `margin`, `border-width`, `border-radius`);
   - combo boxes for keywords and an icon picker for `image: url(...)`.

   Every control is reachable with `Tab`. The swatch and the gradient canvas
   carry an accessible name, the canvas draws a focus ring, `Space` selects one
   of its two handles and the arrow keys move it (`Shift` moves further).
4. Watch the result: every change reaches the component sample immediately and
   the gallery within a quarter of a second, **before any commit**.
5. Press **Commit changes**: only the edited values are patched into the theme
   file, so formatting and untouched rules stay byte-identical.

Edits stay pending (the button counts them) until commit or discard; both
previews always show the pending text and the file changes only on commit. The
**Stylesheet** tab shows the full source for direct editing and refreshes the
designer when it changes.

### Toolbar and shortcuts

- **Library** — *Reload from disk* rereads the open theme and drops edits;
  *Export all themes…* copies every theme into a chosen folder as
  `<folder>/<Theme>/<Theme>.qss` plus `meta.json` and its icons, ready to be
dropped back into a themes directory. The folder must be outside the themes
directory, so a copy never overwrites the theme it came from. The open theme is
exported with the editor text, unsaved edits included. *Export theme previews…* writes a square
  300 × 300 PNG per theme (`<slug>.png`, e.g. `critical.png`) into a chosen
  folder, using the same miniature interface for every theme; the open theme is
  rendered from the editor text.
- **Theme** — *Create new…*, *Save*, *Rename…* and *Export copy…*.

*Create new…* writes `themes/<Name>/<Name>.qss` from the neutral starter
stylesheet (`qss_theme_editor/starter.py`), which has a rule for all 50 supported
components, so a new theme starts complete. *Rename…* updates the directory,
`.qss` file, header, `meta.json` (name, slug, stylesheet, checksum) and any
`duplicate_of` entry pointing at it. Closing with unsaved edits asks whether to
save.

| Action | Menu | Shortcut |
| --- | --- | --- |
| Create a theme from the starter | Theme | `Ctrl+N` |
| Save the theme in place (stylesheet + meta checksum) | Theme | `Ctrl+S` |
| Export a copy elsewhere | Theme | `Ctrl+Shift+S` |
| Export every theme into a folder | Library | — |
| Export a square preview per theme | Library | — |
| Reload the theme from disk | Library | `F5` / `Ctrl+R` |

QSS fails silently in Qt, so the status bar reports the structural problems it
can detect (unbalanced braces or parentheses) instead of claiming that a broken
stylesheet applied.

## Themes

`Clear_Light`, `Corporate_Blue`, `Critical`, `Dark_Night`, `Fox`, `Grey`,
`Green_Accents`, `Lime_Neon`, `MacOS`, `Polychrome`, `Sublime`, `The_Space`,
`The_Viewport`, `Ubuntu`.

| Theme | Bytes | Icons | Icon color | Notes |
| --- | ---: | ---: | --- | --- |
| Clear_Light | 40 710 | 9 | `#000000` | SVG sub-controls |
| Corporate_Blue | 16 576 | 0 | — | |
| Critical | 21 074 | 11 | `#00ffa3` | Original; charcoal editorial, mint and orange details |
| Dark_Night | 14 995 | 0 | — | |
| Fox | 20 295 | 11 | `#f0d27d` | Original; gradient surfaces |
| Green_Accents | 17 220 | 11 | `#a9b7c6` | SVG sub-controls |
| Grey | 23 348 | 0 | — | |
| Lime_Neon | 17 572 | 0 | — | |
| MacOS | 18 992 | 11 | `#272727` | SVG sub-controls |
| Polychrome | 20 302 | 11 | `#f0d878` | Original; coral, gold and violet accents |
| Sublime | 16 569 | 0 | — | |
| The_Space | 27 281 | 0 | — | |
| The_Viewport | 20 532 | 11 | `#b7ef09` | Original; lime on green-black gradients |
| Ubuntu | 18 709 | 11 | `#272727` | SVG sub-controls and the geometry template |

`Fox` is an original theme built for this library: midnight-navy gradient
surfaces, ember and gold accents and custom SVG sub-controls. Its palette comes
from a supplied interface template.

`Polychrome` is the second original theme: charcoal-plum gradient surfaces with
coral, gold and violet accents, a sunset default button and progress bar, gold
slider handles and violet focus rings. Its palette also comes from a supplied
interface template.

`The_Viewport` is the third original theme, derived from the design tokens of
the micmant3d site: green-black layered surfaces, soft white text and an acid
lime (`#b7ef09`) accent that fades to `#78e400` on default buttons, selections
and progress bars. Hairline lime-tinted borders carry the page's web feel into
the widgets.

`Critical` is the fourth original theme, derived from the design tokens of the
Massa Critica site: a charcoal editorial surface, vivid mint (`#00ffa3`) as the
primary accent and bright orange (`#ff6e34`) for hover details, slider handles,
LCD digits and tooltips. Mint-tinted hairlines and orange hover states
reproduce the archive's web interface.

Every theme styles the same component classes, so switching themes never leaves
a widget with the platform look:

```bash
python scripts/complete_themes.py          # append the missing rules
python scripts/complete_themes.py --check  # exit 1 while any theme has a gap
```

Every theme also uses the widget geometry of `Ubuntu`: the same padding,
margins, border radius, border width, sizes, spacing, font size and font family
for the same selector. Only the colours change between themes, so switching
theme never moves the layout. `python scripts/uniform_metrics.py` applies the
template and `--check` reports a theme that drifted from it.

The appended rules use the theme's own palette (base, panel, field, text,
border, accent, inferred from existing rules), so a partial stylesheet such as
`Lime_Neon` grows into a full skin instead of a mismatched one. A class counts
as supported only when the theme has a plain base rule for it: styling just
`QLabel#title` leaves other labels on the platform palette. Sub-control rules
(`::tab`, `::handle`, `::section`, `::indicator`, `::pane`, `::chunk`) always
come with their base rule, which removes platform-coloured holes inside tabs,
scroll areas and headers.

The script also appends rules for the parts Qt paints from the widget palette
even when the widget itself is styled: progress chunks, item-view selection and
alternating rows, LCD backgrounds, checkbox and radio indicators, the default
button frame and focus rings. These rules go after the theme's own rules because
they have to beat rules that only half cover a widget; `--check` reports both
kinds of gap, and a test renders the gallery with two different `QPalette`
values to make sure no card borrows a system colour.

The Windows 11 style paints the current row with `QPalette::Accent` and adds a
2 px accent bar beside the current tree row, ignoring
`selection-background-color` in both cases. The appended `::item:selected` and
`::branch:selected` backgrounds take that painting back, so a theme with an
accent different from its selection colour (`Clear_Light`, `The_Space`) no longer shows
the desktop green. That style also underlines a focused text field with the
accent when the field has no frame of its own: `QLineEdit`, `QTextEdit`,
`QPlainTextEdit`, the spin and date editors and both combo boxes get a 1 px
frame in the theme's border colour when missing one.

Two parts cannot be fixed from a stylesheet: the label Qt draws over a filled
progress bar uses the palette's highlighted text, and some styles draw a 1 px
base line under a tab bar (an app can turn it off with
`tab_bar.setDrawBase(False)`). Upstream ships `Green_Accents.qss` and
`MaterialDark.qss` with the same rules: after standardization they differed only
in the attribution header, so the library keeps one of them (`Green_Accents`);
`duplicate_of` in `meta.json` is still supported for genuinely duplicated
themes.

## Directory contract

```
<Theme>/
  <Theme>.qss       standardized stylesheet (LF, UTF-8)
  icons/svg/*.svg   assets referenced by url(...) in the stylesheet
  meta.json         name, slug, assets, palette, sha256, duplicate_of
```

`url(...)` targets stay relative to the theme directory (`icons/svg/...`). Qt
resolves relative `url()` paths against the process working directory, not
against the `.qss` file, so the loader must rewrite them to absolute paths (or
`QDir.setCurrent`) before applying the stylesheet.

## Standardization

```bash
python scripts/standardize.py          # rewrite themes/ in place
python scripts/standardize.py --check  # exit 1 if not normalized
```

Comments are replaced with one canonical header, whitespace is normalized to
LF and four spaces, and SVG icons get a concrete colour instead of
`currentColor` (which Qt paints black). Details and the per-theme palette are in
the Themes section above.

## Tests

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[editor,dev]"
.venv\Scripts\python.exe -m pytest
```

The suite covers theme data integrity (metadata, assets, baked SVG colours,
`url()` resolution), the API (registry, rewriting, export, rename, in-place
save), the QSS document model (offsets, patching, component grouping), the
designer (type selector and conversions, colour notations and the QSS alpha
scale, swatches without a text copy, icon, border, box and gradient controls,
property finder, pending/commit, a real sample for every styled class) and the
editor (theme selection, debounced preview, save/reopen, reload, validation,
rename). Tests adapt to whatever is in `themes/`, so renames and redesigns do
not break them. `tests/conftest.py` sets `QT_QPA_PLATFORM=offscreen`, so no
display is needed.
