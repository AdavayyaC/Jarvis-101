"""Safe project-local notes path helper."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def notes_path(config: dict[str, Any]) -> Path:
    """Resolve the configured notes file without allowing paths outside the app."""
    relative = Path(config.get("paths", {}).get("notes", "notes.md"))
    if relative.is_absolute():
        raise ValueError("Notes path must be relative to the project directory.")
    root = Path(__file__).resolve().parents[2]
    target = (root / relative).resolve()
    if root.resolve() not in target.parents:
        raise ValueError("Notes path must stay inside the project directory.")
    return target
