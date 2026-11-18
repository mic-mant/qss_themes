# Bundled themes

Eleven Qt Style Sheets, one directory each, self-contained: the standardized
stylesheet plus every asset it references, with `meta.json` recording
provenance. Eight are curated from the collection below; the three app themes at
the end of this file were extracted from the apps that use them.

Source: [hammam999/Enhanced-Qt-StyleSheets-Collection](https://github.com/hammam999/Enhanced-Qt-StyleSheets-Collection)
(branch `main`), an enhanced fork of [GTRONICK/QSS](https://github.com/GTRONICK/QSS).
Fetched verbatim, then standardized by `scripts/standardize.py`.

| Theme | Bytes | Icons | Icon color | Notes |
| --- | ---: | ---: | --- | --- |
| Aqua | 36 771 | 9 | `#000000` | SVG sub-controls |
| ConsoleStyle | 17 496 | 0 | — | colors only |
| ElegantDark | 18 476 | 0 | — | colors only |
| MacOS | 19 303 | 11 | `#272727` | SVG sub-controls |
| ManjaroMix | 16 733 | 11 | `#a9b7c6` | SVG sub-controls |
| NeonButtons | 12 501 | 0 | — | colors only |
| the_space | 21 723 | 0 | — | colors only |
| Ubuntu | 18 839 | 11 | `#272727` | SVG sub-controls |

Upstream ships `ManjaroMix.qss` and `MaterialDark.qss` with the same rules, so
only `ManjaroMix` is bundled; the MaterialDark copy was dropped instead of
shipping a theme identical to another one.

## Directory contract

```
<Theme>/
  <Theme>.qss       standardized stylesheet (LF, UTF-8)
  icons/svg/*.svg   assets referenced by url(...) in the stylesheet
  meta.json         name, slug, assets, palette, sha256, license, duplicate_of
```

`url(...)` targets stay relative to the theme directory (`icons/svg/...`). Qt
resolves relative `url()` paths against the process working directory, not
against the `.qss` file, so the loader must rewrite them to absolute paths (or
`QDir.setCurrent`) before applying the stylesheet.

## Standardization

`python scripts/standardize.py` rewrites the files; `--check` verifies without
writing (exit code 1 when something is not normalized). Steps:

1. **Comments** — every `/* ... */` block is stripped, including the upstream
   author/URL headers, and one canonical three-line attribution header is
   prepended. Rule bodies are untouched: `{`/`}` counts are identical to
   upstream for all eight files.
2. **Whitespace** — leading tabs become four spaces, trailing whitespace is
   removed, blank-line runs collapse to one, each file ends with a single `\n`,
   and line endings are LF.
3. **SVG assets** — upstream icons paint with `currentColor`, which Qt's SVG
   renderer does not resolve (it falls back to black, invisible on dark
   backgrounds). Each `currentColor` is baked to the theme's icon color and the
   white detail stroke inside `checkbox-checked` is baked to the theme
   background, so the check reads as a cut-out. The `<?xml ... ?>` declaration is
   dropped; `width`/`height`/`viewBox` are kept so Qt has an intrinsic size.
4. **Metadata** — `meta.json` `sha256`/`bytes`/`assets`/`palette` are refreshed;
   the `upstream` block keeps the original upstream path, size and hash.

The step is idempotent: a second run changes nothing.

## License and attribution

Both upstream projects are MIT licensed. The collection declares MIT in its
README but ships no `LICENSE` file; the stylesheets are the work of
**Jaime A. Quiroga P. (GTRONICK)** and were enhanced by **hammam999**. Keep
these notices when redistributing.

## App themes

Three themes were extracted from the PySide apps this collection serves:

| Theme | Source | License |
| --- | --- | --- |
| CorporateDark | `video_barcode_gen/themes/corporate_dark.json` | Apache-2.0 |
| SublimeDark | `video_barcode_gen/themes/sublime_dark.json` | Apache-2.0 |
| musicLO_1 | `musicLO/ui/styles.py` (`DARK_THEME_STYLESHEET`) | Apache-2.0 |

They keep their own attribution header and `upstream` block (project, source
path and checksum), so `scripts/standardize.py` skips them and `--check` stays
green for the curated set.
