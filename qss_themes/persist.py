"""Write an edited stylesheet back into its theme directory."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import tempfile
from pathlib import Path

__all__ = [
    "save_stylesheet",
    "write_text_atomic",
    "write_json_atomic",
    "remove_tree",
]


def remove_tree(path: str | Path) -> None:
    """Delete a directory tree, even when the files are read-only.

    ``shutil.rmtree`` fails on Windows when a file or folder carries the
    read-only attribute (a copied theme can), so clear it and retry.
    """

    def clear_and_retry(function, target, _error) -> None:
        os.chmod(target, stat.S_IWRITE)
        function(target)

    shutil.rmtree(path, onexc=clear_and_retry)


def write_text_atomic(path: str | Path, text: str) -> None:
    """Write ``text`` to ``path`` through a temporary file and ``os.replace``.

    A crash or a full disk leaves the previous file in place instead of a
    half-written one.
    """
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
    )
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def write_json_atomic(path: str | Path, data: dict) -> None:
    """Write ``data`` as indented JSON, atomically."""
    write_text_atomic(path, json.dumps(data, indent=2) + "\n")


def save_stylesheet(directory: str | Path, stylesheet: str) -> Path:
    """Write ``stylesheet`` to the theme's ``.qss`` and refresh its checksum.

    The file keeps LF line endings and ends with a single newline. ``meta.json``
    gets the new ``sha256``/``bytes`` so the theme stays self-describing. Both
    files are written atomically. Returns the stylesheet path.
    """
    theme_dir = Path(directory)
    meta_path = theme_dir / "meta.json"
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"not a theme directory (no meta.json): {theme_dir}") from exc
    except ValueError as exc:
        raise ValueError(f"{theme_dir.name}: meta.json is not valid JSON: {exc}") from exc

    target = theme_dir / str(meta.get("stylesheet") or f"{theme_dir.name}.qss")
    if not target.parent.is_dir():
        raise FileNotFoundError(f"theme directory is gone: {theme_dir}")

    text = stylesheet.replace("\r\n", "\n").replace("\r", "\n")
    if not text.endswith("\n"):
        text += "\n"
    data = text.encode("utf-8")

    try:
        write_text_atomic(target, text)
        meta["sha256"] = hashlib.sha256(data).hexdigest()
        meta["bytes"] = len(data)
        write_json_atomic(meta_path, meta)
    except OSError as exc:
        raise OSError(f"could not save theme {theme_dir.name}: {exc}") from exc
    return target
