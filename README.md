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
    <Name>.qss           stylesheet, verbatim from upstream
    icons/svg/*.svg      only the icons that stylesheet references
    meta.json            provenance: upstream path, sha256, assets, license
qss_themes/              package: Theme, ThemeRegistry, loader
qss_theme_editor/        package: visual QSS editor with live preview
```

## Install

```bash
python -m venv .venv
source .venv/Scripts/activate   # Windows: .venv\Scripts\activate
pip install -e ".[editor,dev]"
```

The theme files need no dependencies; `editor` pulls in PySide6 and `dev` adds
pytest.

## Themes

`AMOLED`, `Aqua`, `ConsoleStyle`, `ElegantDark`, `MacOS`, `ManjaroMix`,
`MaterialDark`, `NeonButtons`, `Ubuntu`.

Upstream ships the same stylesheet content as both `ManjaroMix.qss` and
`MaterialDark.qss`; `themes/MaterialDark/meta.json` records
`"duplicate_of": "ManjaroMix"`.

## Status

- [x] Repository setup: `pyproject.toml`, package skeleton, `.gitignore`
- [x] Theme collection: 9 stylesheets downloaded and normalized
- [ ] Standardization: comment cleanup, SVG resolution
- [ ] API package: `Theme`, `ThemeRegistry`, loader
- [ ] Visual editor: QSS editor with live preview
- [ ] Tests: editor works, API applies styles
