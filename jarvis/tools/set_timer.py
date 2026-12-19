"""Set a timer tool."""

from __future__ import annotations

import logging
from typing import Any

from .registry import register_tool
from .reminders import schedule

logger = logging.getLogger(__name__)


@register_tool(
    "set_timer",
    "Set a timer that announces itself when it finishes.",
    {
        "type": "object",
        "properties": {
            "seconds": {"type": "integer", "minimum": 1, "maximum": 86400},
            "label": {"type": "string", "maxLength": 120},
        },
        "required": ["seconds"],
        "additionalProperties": False,
    },
)
def set_timer(seconds: int, config: dict[str, Any], label: str = "Your timer") -> str:
    """Schedule an in-memory timer between one second and one day."""
    if seconds < 1 or seconds > 86400:
        return "Timer duration must be from 1 second to 24 hours."
    safe_label = " ".join(label.split())[:120] or "Your timer"
    try:
        schedule(seconds, f"{safe_label} is finished.")
    except (RuntimeError, ValueError):
        logger.exception("Unable to create timer")
        return "Sorry, I couldn't set that timer."
    return f"Timer set for {seconds} seconds."
