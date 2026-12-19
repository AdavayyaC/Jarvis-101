"""Read recent content from the local Markdown notes file."""

from __future__ import annotations

import logging
from typing import Any

from . import notes
from .registry import register_tool

logger = logging.getLogger(__name__)


@register_tool(
    "read_notes",
    "Read the most recent notes from the local notes.md file.",
    {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
)
def read_notes(config: dict[str, Any]) -> str:
    """Return a bounded amount of local note content."""
    try:
        path = notes.notes_path(config)
        if not path.exists():
            return "You don't have any notes yet."
        content = path.read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        logger.exception("Unable to read notes")
        return "Sorry, I couldn't read your notes."
    if not content:
        return "You don't have any notes yet."
    return content[-6000:]
