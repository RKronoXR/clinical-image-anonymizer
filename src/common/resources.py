from __future__ import annotations

import sys
from pathlib import Path


def resource_path(relative_path: str | Path) -> Path:
    """Resolve a bundled resource in source and PyInstaller executions."""
    project_root = Path(__file__).resolve().parents[2]
    base_path = Path(getattr(sys, "_MEIPASS", project_root))
    return base_path / Path(relative_path)
