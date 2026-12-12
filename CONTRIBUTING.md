# Contributing

Thanks for helping. This repository holds two things: the stylesheets in `themes/`, and the
`qss_themes` Python API plus the `qss_theme_editor` visual editor. Themes are the main subject
of outside contributions.

## Set up a checkout

You need Python 3.12 or later.

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -e ".[editor,dev]"   # Windows
.venv/bin/python -m pip install -e ".[editor,dev]"           # Linux and macOS
```

`editor` installs PySide6, `dev` installs pytest and pytest-qt. `pyproject.toml` is the only
dependency manifest. Tests run headless: `tests/conftest.py` sets `QT_QPA_PLATFORM=offscreen`.

## Send a theme

One theme per pull request. The request must contain:

1. `themes/<Name>/<Name>.qss` — the stylesheet.
2. `themes/<Name>/meta.json` — `name`, `slug`, `stylesheet`, `license`, `palette`, `assets`,
   `sha256`, `bytes`. The editor writes and refreshes it; do not hand-edit the checksum. The
   `license` field is `"MIT"` and `scripts/standardize.py` writes it for you.
3. `themes/<Name>/icons/svg/*.svg` — only the icons the stylesheet references. Delete unused
   icons. Colours inside the SVGs are baked from the palette by `scripts/standardize.py`.
4. `docs/previews/<slug>.png` — the thumbnail. Generate it, do not crop or draw it.

The theme must follow these rules:

- Every supported component has a plain base rule. Sub-control rules come with their base rule.
  **Theme → Create new…** in the editor writes a starter with all of them; start there, or copy
  `themes/Ubuntu` and rename the folder and the `.qss` file.
- Geometry comes from `Ubuntu`: the same padding, margins, radii, sizes, spacing and fonts.
  A theme changes colours, not layout. `scripts/uniform_metrics.py` copies the geometry.
- The header comment is the single neutral line `/* <Name> - Qt Style Sheet */`. No licence
  text, no provenance, no author notes in the stylesheet. The licence lives in `meta.json` as
  `"license": "MIT"`, and nothing else.
- Keep the QSS values byte-stable. Edit only the declarations you change and keep the current
  notation: `rgba()` alpha on the Qt 0–255 scale, hex, named colours, `qlineargradient(…)`.
  The editor does this for you.
- If the theme is a real duplicate of another theme, set `duplicate_of` in `meta.json`. Do not
  add a second copy of the same stylesheet.

## Checks before you push

Run them in the checkout root. Each `--check` mode prints the drift and exits non-zero.

```bash
python -m pytest
python scripts/standardize.py --check
python scripts/complete_themes.py --check
python scripts/uniform_metrics.py --check
python scripts/make_previews.py            # after a visual change only
```

To regenerate the thumbnails yourself, use the editor: **Library → Export theme previews…**.
Every preview is the same miniature interface on a 300 × 300 canvas, so the themes compare
directly. The script writes `docs/previews/<slug>.png` for every bundled theme; commit only the
files your change affects.

The scripts import the packages, so run them after the editable install. Without an install, put
the checkout root on the path: `PYTHONPATH=. python scripts/<script>.py --check`.

Then open a pull request and say which checks you ran, and what you could not run.

## Rights of a theme

The repository licenses everything under MIT. A theme therefore needs to be yours to give:

- Send a theme you wrote yourself, or one that is public domain or CC0.
- Do not send a theme copied from another project under a different licence (GPL, or an
  unknown licence).
- Say in the pull request: "I wrote this theme and I license it under MIT." If you did not write
  all of it, name the source and its licence, and wait for an answer before you continue.
- Keep that statement in the pull request. Do not change `"license": "MIT"` in `meta.json`,
  and do not add an author or source line to the `.qss` file.
- If the source needs a credit, the maintainer adds it to the README, not to the theme.

## Fork this repository

You can fork and publish your own releases with the same system:

1. On GitHub, press **Fork**, then clone your fork:
   `git clone https://github.com/<you>/qss_themes.git`.
2. Open the **Actions** tab and enable the workflows. GitHub turns them off in a new fork.
3. Rename `origin` to `upstream` and add your fork as `origin`:
   `git remote rename origin upstream` and
   `git remote add origin https://github.com/<you>/qss_themes.git`.
4. Work as usual. Pull the upstream work with `git fetch upstream` and
   `git merge upstream/main`.
5. Release with the same steps as below, from your own copy. Your tags and releases live in
   your fork, so the version numbers do not clash with this repository.
6. In the app that uses the themes, point the submodule at your fork and pin the tag you want.

A clone that keeps this repository as `origin` keeps its tags. `git fetch --tags` copies new
ones.

## Release a version

A release is a git tag. The tag starts the `Release` workflow, which runs the tests, checks the
tag against the version and the changelog, and writes the GitHub release. There is no PyPI
publication.

1. Move the `Unreleased` entries of `CHANGELOG.md` into a new section with today's date, for
   example `## [1.1.0] - 2027-01-20`.
2. Set the same number in `project.version` in `pyproject.toml`.
3. Run the checks: `python -m pytest`, then the three scripts with `--check`.
4. Confirm the pair: `python scripts/release.py check v1.1.0`. It names the file that is wrong.
5. Commit the two files, tag and push:

   ```bash
   git add CHANGELOG.md pyproject.toml
   git commit -m "Release v1.1.0"
   git tag -a v1.1.0 -m "v1.1.0"
   git push origin main --tags
   ```

Pick the number like this:

| Change | Version |
| --- | --- |
| A break in `ThemeRegistry`, `Theme.apply()`, the theme folder layout or the `meta.json` keys | major |
| A new theme, editor feature or script | minor |
| A fixed colour, parser bug or wrong text | patch |

A tag that does not match `pyproject.toml`, or a version with no changelog section, fails the
release job and publishes nothing.

## Change the editor or the API

- Keep the smallest change that meets the request and follows the existing module layout:
  `qss_themes/` for the library, `qss_theme_editor/` for the window and the designer.
- Add no runtime dependency. PySide6 is optional (`editor` extra) and stays out of
  `qss_themes/`.
- Keep `tests/` green, and add a test when you change behaviour.
- The public interface must keep working for the sibling apps that use this repository as a
  submodule. A change that breaks `ThemeRegistry`, `Theme.apply()` or the theme folder layout
  needs a major version.

## Spelling and language

Use English in code, identifiers, comments, documentation and user-facing text. Use British
spelling: "Colour", "colour". Do not translate theme names, stylesheet values or `meta.json`
data.

## Licence

By sending a pull request you agree to publish your contribution under the MIT licence in
[LICENSE.md](LICENSE.md).
