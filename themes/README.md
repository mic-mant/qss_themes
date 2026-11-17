# Bundled themes

Nine Qt Style Sheets, one directory each, self-contained: the standardized
stylesheet plus every asset it references, with `meta.json` recording
provenance.

Source: [hammam999/Enhanced-Qt-StyleSheets-Collection](https://github.com/hammam999/Enhanced-Qt-StyleSheets-Collection)
(branch `main`), an enhanced fork of [GTRONICK/QSS](https://github.com/GTRONICK/QSS).
Fetched verbatim, then standardized by `scripts/standardize.py`.

| Theme | Bytes | Icons | Icon color | Notes |
| --- | ---: | ---: | --- | --- |
| AMOLED | 14 293 | 0 | — | colors only |
| Aqua | 31 015 | 9 | `#000000` | SVG sub-controls |
| ConsoleStyle | 6 193 | 0 | — | colors only |
| ElegantDark | 7 760 | 0 | — | colors only |
| MacOS | 13 779 | 11 | `#272727` | SVG sub-controls |
| ManjaroMix | 10 811 | 11 | `#a9b7c6` | SVG sub-controls |
| MaterialDark | 10 815 | 11 | `#a9b7c6` | same rules as ManjaroMix, different header |
| NeonButtons | 1 966 | 0 | — | buttons only |
| Ubuntu | 12 861 | 11 | `#272727` | SVG sub-controls |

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
   upstream for all nine files.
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
