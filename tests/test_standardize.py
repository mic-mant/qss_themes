"""The standardization check passes on the bundled themes."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_standardize_check_passes() -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "standardize.py"), "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "themes standardized" in result.stdout
