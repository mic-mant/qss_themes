"""Write an edited stylesheet back into its theme directory."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

__all__ = ["save_stylesheet"]


def save_stylesheet(directory: str | Path, stylesheet: str) -> Path:
    """Write ``stylesheet`` to the theme's ``.qss`` and refresh its checksum.

    The file keeps LF line endings and ends with a single newline. ``meta.json``
    gets the new ``sha256``/``bytes`` so the theme stays self-describing.
    Returns the stylesheet path.
    """
    theme_dir = Path(directory)
    meta_path = theme_dir / "meta.json"
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"not a theme directory (no meta.json): {theme_dir}") from exc

    target = theme_dir / str(meta.get("stylesheet") or f"{theme_dir.name}.qss")
    if not target.parent.is_dir():
        raise FileNotFoundError(f"theme directory is gone: {theme_dir}")

    text = stylesheet.replace("\r\n", "\n").replace("\r", "\n")
    if not text.endswith("\n"):
        text += "\n"
    data = text.encode("utf-8")
    target.write_bytes(data)

    meta["sha256"] = hashlib.sha256(data).hexdigest()
    meta["bytes"] = len(data)
    with meta_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(meta, indent=2) + "\n")
    return target
