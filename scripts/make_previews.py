"""Render the square theme previews shown in the README.

Every theme gets the same miniature interface (``qss_theme_editor.thumbnails``)
on a 300 x 300 canvas, so the images can be compared side by side. The editor
writes the same files through *Library > Export theme previews…*.

Usage::

    python scripts/make_previews.py                   # write docs/previews/*.png
    python scripts/make_previews.py --format webp     # lighter WebP files
    python scripts/make_previews.py --output /tmp/x   # another folder
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREVIEWS_DIR = ROOT / "docs" / "previews"

# Run from a checkout without installing the packages first.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# The thumbnails are grabbed without opening a window (see the generator), so
# the normal platform is kept: the headless ``offscreen`` platform can lose the
# system fonts and draw the labels as empty boxes.
from PySide6.QtWidgets import QApplication  # noqa: E402

from qss_themes import ThemeRegistry  # noqa: E402
from qss_theme_editor.thumbnails import (  # noqa: E402
    IMAGE_FORMATS,
    generate_theme_thumbnails,
)


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="make_previews",
        description="Render one square 300 x 300 thumbnail per bundled theme.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PREVIEWS_DIR,
        metavar="DIR",
        help="folder for the images (default: docs/previews)",
    )
    parser.add_argument(
        "--format",
        default="png",
        choices=sorted(IMAGE_FORMATS),
        help="image format to write (default: png)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(list(sys.argv[1:] if argv is None else argv))
    app = QApplication.instance() or QApplication(sys.argv[:1])

    written = generate_theme_thumbnails(
        ThemeRegistry(),
        args.output,
        image_format=IMAGE_FORMATS[args.format],
    )
    app.processEvents()

    for path in written:
        try:
            shown = path.relative_to(ROOT)
        except ValueError:
            shown = path
        print(shown)
    print(f"{len(written)} previews in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
