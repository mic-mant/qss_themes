"""Standardize the bundled QSS themes.

Phase 3 of the project:

* strip every CSS comment, then prepend one canonical attribution header;
* normalize whitespace (leading tabs -> 4 spaces, no trailing spaces, at most
  one blank line between rules, single trailing newline, LF endings);
* "resolve" the SVG assets: Qt's SVG renderer does not understand
  ``currentColor`` (it paints black), so bake the theme's icon colour into each
  icon, and the theme's background colour into the inner white strokes of the
  checked indicators;
* refresh the checksums in ``themes/<Name>/meta.json`` and declare the MIT licence there.

Usage::

    python scripts/standardize.py            # rewrite files in place
    python scripts/standardize.py --check    # exit 1 if anything is not normalized
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

THEMES_DIR = Path(__file__).resolve().parent.parent / "themes"
TAB = "    "

#: Every theme ships under the repository licence, so ``meta.json`` says so and
#: ``--check`` fails when a theme lacks the field or declares another licence.
LICENSE = "MIT"

#: The canonical ``meta.json`` key order; unknown keys follow, in their own order.
META_ORDER = (
    "name",
    "slug",
    "stylesheet",
    "license",
    "assets",
    "icon_count",
    "duplicate_of",
    "palette",
    "standardized",
    "sha256",
    "bytes",
)

# icon: colour baked into currentColor; inner: colour for the white detail
# strokes of checked indicators (visually a cut-out of the widget background).
# Fallback for themes that predate ``meta.palette``; the theme's own metadata is
# authoritative, so renaming a theme never leaves this table stale.
PALETTES: dict[str, dict[str, str]] = {
    "Clear_Light": {"icon": "#000000", "inner": "#ececec"},
    "MacOS": {"icon": "#272727", "inner": "#ececec"},
    "Green_Accents": {"icon": "#a9b7c6", "inner": "#1e1d23"},
    "Ubuntu": {"icon": "#272727", "inner": "#f0f0f0"},
}

COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
XML_DECL_RE = re.compile(r"^\s*<\?xml[^>]*\?>\s*")
CURRENT_COLOR_RE = re.compile(r"currentColor", re.IGNORECASE)
WHITE_PAINT_RE = re.compile(r'(?P<attr>stroke|fill)="(?:white|#fff|#ffffff)"', re.IGNORECASE)
URL_RE = re.compile(r"url\(\s*(['\"]?)([^)'\"]+)\1\s*\)", re.IGNORECASE)
NON_FILE = ("data:", "http:", "https:", ":/", "qrc:")

HEADER = """\
/* {name} - Qt Style Sheet */
"""


def tidy(text: str) -> str:
    """Normalize indentation and blank lines; return text with one final newline."""
    lines: list[str] = []
    for raw in text.splitlines():
        line = raw.replace("\t", TAB).rstrip()
        if not line:
            if lines and lines[-1] != "":
                lines.append("")
            continue
        lines.append(line)
    while lines and lines[0] == "":
        lines.pop(0)
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + "\n"


def standardize_qss(name: str, original: str) -> str:
    body = COMMENT_RE.sub("", original)
    if "/*" in body or "*/" in body:
        raise SystemExit(f"{name}: unbalanced comment markers after stripping")
    body = tidy(body)
    if not body.strip():
        raise SystemExit(f"{name}: stylesheet is empty after stripping comments")
    return tidy(HEADER.format(name=name)) + "\n" + body


def standardize_svg(text: str, palette: dict[str, str]) -> str:
    svg = XML_DECL_RE.sub("", text)
    svg = CURRENT_COLOR_RE.sub(palette["icon"], svg)
    svg = WHITE_PAINT_RE.sub(lambda m: f'{m.group("attr")}="{palette["inner"]}"', svg)
    return tidy(svg)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_meta(theme_dir: Path) -> dict:
    return json.loads((theme_dir / "meta.json").read_text(encoding="utf-8"))


def theme_palette(theme_dir: Path, meta: dict) -> dict[str, str] | None:
    """Return the palette declared in ``meta.json``, else the legacy fallback.

    The metadata is the single source of truth: the theme directory name can
    change, while ``meta.palette`` travels with the theme.
    """
    declared = meta.get("palette")
    if isinstance(declared, dict) and declared.get("icon") and declared.get("inner"):
        return {"icon": str(declared["icon"]), "inner": str(declared["inner"])}
    return PALETTES.get(theme_dir.name)


def ordered_meta(meta: dict) -> dict:
    """The metadata in the canonical key order, with unknown keys kept at the end."""
    ordered = {key: meta[key] for key in META_ORDER if key in meta}
    ordered.update({key: value for key, value in meta.items() if key not in ordered})
    return ordered


def asset_refs(qss_text: str) -> list[str]:
    refs: list[str] = []
    for match in URL_RE.finditer(qss_text):
        ref = match.group(2).strip()
        if ref.lower().startswith(NON_FILE) or ref in refs:
            continue
        refs.append(ref)
    return refs


def process(theme_dir: Path, check: bool) -> int:
    """Standardize one theme directory. Returns the number of files that differ."""
    name = theme_dir.name
    meta = load_meta(theme_dir)
    qss_path = theme_dir / f"{name}.qss"
    original = qss_path.read_text(encoding="utf-8")
    standardized = standardize_qss(name, original)

    changed = 0
    if standardized != original:
        changed += 1
        if not check:
            qss_path.write_bytes(standardized.encode("utf-8"))

    palette = theme_palette(theme_dir, meta)
    refs = asset_refs(standardized)
    icons = [r for r in refs if r.lower().endswith(".svg")]
    if icons and not palette:
        raise SystemExit(f"{name}: icons referenced but no palette declared in meta.json")
    for ref in icons:
        svg_path = theme_dir / ref
        if not svg_path.is_file():
            raise SystemExit(f"{name}: referenced asset missing: {ref}")
        original_svg = svg_path.read_text(encoding="utf-8")
        new_svg = standardize_svg(original_svg, palette)  # type: ignore[arg-type]
        if new_svg != original_svg:
            changed += 1
            if not check:
                svg_path.write_bytes(new_svg.encode("utf-8"))

    if check:
        if meta.get("license") != LICENSE:
            print(
                f"{name:<13} meta.json license={meta.get('license')!r} "
                f"expected {LICENSE!r}"
            )
            changed += 1
        return changed

    data = qss_path.read_bytes()
    meta["license"] = LICENSE
    meta["assets"] = refs
    meta["icon_count"] = len(icons)
    meta["palette"] = {"icon": palette["icon"], "inner": palette["inner"]} if palette else None
    meta["standardized"] = 1
    meta["sha256"] = sha256(data)
    meta["bytes"] = len(data)
    meta = ordered_meta(meta)
    with (theme_dir / "meta.json").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(meta, indent=2) + "\n")
    print(
        f"{name:<13} qss={len(data):>6}B icons={len(icons):>2} "
        f"changed={changed} sha256={meta['sha256'][:12]}"
    )
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="do not write; exit 1 if any theme is not standardized",
    )
    args = parser.parse_args(argv)

    theme_dirs = sorted(p for p in THEMES_DIR.iterdir() if (p / "meta.json").is_file())
    if not theme_dirs:
        raise SystemExit(f"no themes found under {THEMES_DIR}")

    total = sum(process(d, args.check) for d in theme_dirs)
    if args.check:
        if total:
            print(f"not standardized: {total} file(s) differ")
            return 1
        print(f"all {len(theme_dirs)} themes standardized")
    return 0


if __name__ == "__main__":
    sys.exit(main())
