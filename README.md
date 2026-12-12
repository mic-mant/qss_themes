# qss_themes

[![PySide6 6.7+](https://img.shields.io/badge/PySide6-6.7%2B-41CD52?logo=qt&logoColor=white)](https://pypi.org/project/PySide6/)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Licence: MIT](https://img.shields.io/badge/Licence-MIT-yellow)](LICENSE.md)

A collection of self-contained Qt Style Sheets for PySide6 applications, with a small Python API and a visual editor that changes only the values you edit.

## Theme gallery

| ![Clear_Light](docs/previews/clear_light.png)<br>**Clear_Light** | ![Corporate_Blue](docs/previews/corporate_blue.png)<br>**Corporate_Blue** | ![Critical](docs/previews/critical.png)<br>**Critical** | ![Dark_Night](docs/previews/dark_night.png)<br>**Dark_Night** | ![Fox](docs/previews/fox.png)<br>**Fox** |
| :-: | :-: | :-: | :-: | :-: |
| ![Green_Accents](docs/previews/green_accents.png)<br>**Green_Accents** | ![Grey](docs/previews/grey.png)<br>**Grey** | ![Lime_Neon](docs/previews/lime_neon.png)<br>**Lime_Neon** | ![MacOS](docs/previews/macos.png)<br>**MacOS** | ![Polychrome](docs/previews/polychrome.png)<br>**Polychrome** |
| ![Strawberry](docs/previews/strawberry.png)<br>**Strawberry** | ![Sublime](docs/previews/sublime.png)<br>**Sublime** | ![The_Space](docs/previews/the_space.png)<br>**The_Space** | ![The_Viewport](docs/previews/the_viewport.png)<br>**The_Viewport** | ![Ubuntu](docs/previews/ubuntu.png)<br>**Ubuntu** |

## Installation (git submodule)

Add the library to an existing project as a submodule:

```bash
git submodule add https://github.com/mic-mant/qss_themes.git qss_themes
git submodule update --init
```

Update it later:

```bash
git submodule update --remote qss_themes
```

That command follows the head of `main`. To stay on a tested version, pin a release tag:

```bash
git -C qss_themes checkout v1.0.0
```

Then commit the new submodule pointer in your project. The [changelog](CHANGELOG.md) lists what
changed in each version.

Keep the themes in the submodule. Do not copy stylesheets or icons into the app.

## Quickstart (PySide6)

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "qss_themes"))  # submodule root

from PySide6.QtWidgets import QApplication
from qss_themes import ThemeRegistry

app = QApplication([])
theme = ThemeRegistry()["Ubuntu"]      # name or slug, case-insensitive
theme.apply()                          # or theme.apply(window) for one widget
```

`theme.apply()` hands Qt `theme.qss`: the same stylesheet with every `url()` pointing at the theme's own SVG folder, so the icons load without copying or rewriting anything. Use `registry.names()` to list every theme, and `theme.qss` or `theme.stylesheet` if you need the text yourself.

## Visual theme editor

```bash
python -m pip install -e ".[editor]"
qss-theme-editor
```

Pass `--theme Green_Accents` to open another theme, or `--themes-dir path` to browse a different folder.

- Live preview on the selected component and on a full gallery, before you commit.
- Colour picker with alpha, gradient editor with draggable handles and colour stops, icon picker, border and side controls.
- **Commit** patches only the edited declarations: formatting and untouched rules stay byte-identical.
- Export one theme, every theme, or a square PNG preview per theme.
- Create a theme from a starter with all 50 supported components, then rename it in place.
- Every control works with the keyboard; swatches and the gradient canvas carry accessible names.
- No runtime dependency beyond the Qt binding.

## Create or customise a theme

A theme is one directory:

```
themes/
  MyTheme/
    MyTheme.qss          the stylesheet
    meta.json            name, slug, stylesheet, license, palette, assets, checksum
    icons/svg/*.svg      only the icons the stylesheet references
```

1. In the editor, choose **Theme → Create new…**. It writes `themes/MyTheme/MyTheme.qss` with a rule for every supported component. Or copy a bundled folder (`themes/Ubuntu`, for example) and rename the `.qss` file.
2. Edit the colours in the designer. Every theme uses the geometry of `Ubuntu` — the same padding, margins, radii, sizes, spacing and fonts — so a new theme changes colours, not layout.
3. `meta.json` holds `name`, `slug`, `stylesheet`, `license`, `palette`, `assets`, `sha256` and `bytes`. The editor refreshes the checksum and size when it saves. `license` is always `"MIT"`: `scripts/standardize.py` writes it and CI fails without it. Icons referenced as `url(icons/svg/...)` stay relative to the theme folder.
4. Keep the stylesheet text you did not edit. The designer reads the current notation (`rgba()` alpha on the QSS 0–255 scale, hex, named colours, `qlineargradient(...)`) and writes back the same spelling.

To load a theme from outside the bundled folder, point the registry at it:

```python
from qss_themes import ThemeRegistry

registry = ThemeRegistry("path/to/themes")   # or set QSS_THEMES_DIR
theme = registry["MyTheme"]
```

## Contributing

Themes and code are welcome. Every theme in this repository is MIT, and every new theme must be
MIT too. [CONTRIBUTING.md](CONTRIBUTING.md) has the full rules. The short version:

1. Fork the repository, clone your fork, then open **Actions → Enable workflows** once.
2. Make a branch: `git switch -c my-theme`.
3. Start from `themes/Ubuntu`, or open the editor and choose **Theme → Create new…**.
4. Change the colours and keep the geometry of `Ubuntu`. Keep the header comment
   `/* Name - Qt Style Sheet */` and the existing QSS notation.
5. Generate the preview with `python scripts/make_previews.py` and keep
   `docs/previews/<slug>.png`.
6. Run the checks: `python -m pytest`, then `standardize.py`, `complete_themes.py` and
   `uniform_metrics.py` with `--check`.
7. Push the branch and open a pull request. One theme per pull request. Say which checks you ran.
8. The `tests` job must be green before the merge.

Send only a theme you wrote yourself, or one that is public domain or CC0. Do not send a theme
copied from a project with another licence. Write in the pull request: "I wrote this theme and I
license it under MIT."

## Licence and credits

MIT — see [LICENSE.md](LICENSE.md). © 2026 mic-mant.

Current version: 1.0.0. See [CHANGELOG.md](CHANGELOG.md).
