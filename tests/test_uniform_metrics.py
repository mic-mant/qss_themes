"""Every theme uses the Ubuntu widget geometry.

Switching themes must change the colours only: a button, a field or a tab that
grows or shrinks would move the layout around, so the previews and the gallery
would differ in size as well as in colour.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_uniform_metrics_check_passes() -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "uniform_metrics.py"), "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "use the Ubuntu metrics" in result.stdout
