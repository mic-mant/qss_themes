# Changelog

All notable changes to this project are recorded in this file. The project uses
[Semantic Versioning](https://semver.org/): a **major** version changes the public interface or the
theme folder layout, a **minor** version adds themes or features, and a **patch** version fixes
behaviour. Each section uses the headings from [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Fixed

- `Dark_Night`: added hover, focus and popup item hover/selected styles for `QComboBox` and list views so dropdown items remain legible on hover.

## [1.0.0] - 2026-12-12

### Added

- `Theme`, `ThemeRegistry` and `Theme.apply()`; the registry accepts a folder, `QSS_THEMES_DIR` or
  the bundled themes, and `get()` returns `None` for an unknown name.
- `theme.qss` returns the stylesheet with every `url()` pointing at the theme's own icon folder.
- 15 self-contained themes, each with a `.qss` file, its icons in `icons/svg/` and a `meta.json`
  record with the palette and the stylesheet checksum.
- Visual editor (`qss-theme-editor`): designer with typed fields, live preview, stylesheet tab,
  gallery, create, save, rename and export, all keyboard accessible.
- Export of one theme, every theme, or a 300 × 300 PNG preview per theme.
- `scripts/standardize.py`, `scripts/complete_themes.py`, `scripts/uniform_metrics.py` and
  `scripts/make_previews.py`; each of the first three has a `--check` mode for CI.
- `CONTRIBUTING.md` with the theme rules, the checks and the release process.
- Every theme declares `"license": "MIT"` in `meta.json`; `standardize.py --check` and a test keep
  it there.
- CI runs the tests and the theme checks on every push and pull request; a `v*` tag publishes a
  GitHub release from this file.

### Notes

- The themes share the geometry of `Ubuntu`: a theme changes colours, not layout.
- Edits keep the untouched declarations byte-identical, including `rgba()` alpha on the 0–255
  scale.
- MIT licence.
