# Bundled themes

Nine Qt Style Sheets, one directory each, self-contained: the stylesheet plus
every asset it references, with `meta.json` recording provenance.

Source: [hammam999/Enhanced-Qt-StyleSheets-Collection](https://github.com/hammam999/Enhanced-Qt-StyleSheets-Collection)
(branch `main`), an enhanced fork of [GTRONICK/QSS](https://github.com/GTRONICK/QSS).

| Theme | Bytes | Referenced assets | Notes |
| --- | ---: | ---: | --- |
| AMOLED | 13 708 | 0 | no images, colors only |
| Aqua | 31 563 | 9 | SVG sub-controls |
| ConsoleStyle | 5 923 | 0 | no images |
| ElegantDark | 7 630 | 0 | no images |
| MacOS | 14 350 | 11 | SVG sub-controls |
| ManjaroMix | 11 184 | 11 | SVG sub-controls |
| MaterialDark | 11 184 | 11 | identical content to ManjaroMix upstream |
| NeonButtons | 1 932 | 0 | buttons only, no images |
| Ubuntu | 13 880 | 11 | SVG sub-controls |

## Directory contract

```
<Theme>/
  <Theme>.qss       stylesheet, byte-identical to upstream
  icons/svg/*.svg   assets referenced by url(...) in the stylesheet
  meta.json         name, slug, assets, sha256, license, duplicate_of
```

`url(...)` targets are kept at the same relative paths as upstream
(`icons/svg/...`). Qt resolves relative `url()` paths against the current
working directory, not against the `.qss` file, so callers must either change
into the theme directory or rewrite the paths; the API handles that.

`meta.json` `upstream.sha256` is the hash of the packaged stylesheet, so it
doubles as a check that later standardization steps changed the file
deliberately.

## License and attribution

Both upstream projects are MIT licensed. The collection declares MIT in its
README but ships no `LICENSE` file; the stylesheets are the work of
**Jaime A. Quiroga P. (GTRONICK)** and were enhanced by **hammam999**. Keep
these notices when redistributing.
