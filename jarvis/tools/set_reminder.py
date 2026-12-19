"""Set a spoken reminder tool."""

from __future__ import annotations

import logging
from typing import Any

from .registry import register_tool
from .reminders import schedule

logger = logging.getLogger(__name__)


@register_tool(
    "set_reminder",
    "Set a spoken reminder that will be announced after a delay.",
    {
        "type": "object",
        "properties": {
            "seconds": {"type": "integer", "minimum": 1, "maximum": 86400},
            "message": {"type": "string", "minLength": 1, "maxLength": 200},
        },
        "required": ["seconds", "message"],
        "additionalProperties": False,
    },
)
def set_reminder(seconds: int, message: str, config: dict[str, Any]) -> str:
    """Schedule a spoken reminder with a bounded delay and message."""
    if seconds < 1 or seconds > 86400:
        return "Reminder duration must be from 1 second to 24 hours."
    safe_message = " ".join(message.split())[:200]
    if not safe_message:
        return "Please tell me what to remind you about."
    try:
        schedule(seconds, f"Reminder: {safe_message}.")
    except (RuntimeError, ValueError):
        logger.exception("Unable to create reminder")
        return "Sorry, I couldn't set that reminder."
    return f"I'll remind you in {seconds} seconds."
