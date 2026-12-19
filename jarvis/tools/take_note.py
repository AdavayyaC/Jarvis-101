"""Append a note to the local Markdown notes file."""

from __future__ import annotations

import logging
from typing import Any

from . import notes
from .registry import register_tool

logger = logging.getLogger(__name__)


@register_tool(
    "take_note",
    "Append a short note to the local notes.md file.",
    {
        "type": "object",
        "properties": {"note": {"type": "string", "minLength": 1, "maxLength": 2000}},
        "required": ["note"],
        "additionalProperties": False,
    },
)
def take_note(note: str, config: dict[str, Any]) -> str:
    """Append text as a single safe Markdown bullet."""
    content = " ".join(note.split())
    if not content or len(content) > 2000:
        return "Please provide a note of 1 to 2000 characters."
    try:
        path = notes.notes_path(config)
        with path.open("a", encoding="utf-8") as notes_file:
            notes_file.write(f"- {content}\n")
    except (OSError, ValueError):
        logger.exception("Unable to save a note")
        return "Sorry, I couldn't save that note."
    logger.info("Saved a local note")
    return "I've saved that note."
