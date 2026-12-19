"""Local date and time tool."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .registry import register_tool


@register_tool(
    "get_time_and_date",
    "Get the laptop's local date and time.",
    {"type": "object", "properties": {}, "required": [], "additionalProperties": False},
)
def get_time_and_date(config: dict[str, Any]) -> str:
    """Return the current local date and time."""
    return datetime.now().astimezone().strftime("%A, %B %d, %Y at %I:%M %p %Z")
