"""Safely open an HTTP(S) website."""

from __future__ import annotations

import logging
import re
import webbrowser
from typing import Any
from urllib.parse import urlsplit

from .registry import register_tool

logger = logging.getLogger(__name__)


@register_tool(
    "open_website",
    "Open a website using an HTTP or HTTPS URL.",
    {
        "type": "object",
        "properties": {"url": {"type": "string", "minLength": 1}},
        "required": ["url"],
        "additionalProperties": False,
    },
)
def open_website(url: str, config: dict[str, Any]) -> str:
    """Open only well-formed HTTP(S) URLs."""
    candidate = url.strip()
    if len(candidate) > 2048 or any(ord(char) < 32 for char in candidate):
        return "That website address doesn't look valid."
    if re.match(r"^[a-z][a-z0-9+.-]*:", candidate, re.IGNORECASE) and not re.match(
        r"^https?://", candidate, re.IGNORECASE
    ):
        return "That website address doesn't look valid."
    if not re.match(r"^https?://", candidate, re.IGNORECASE):
        candidate = "https://" + candidate
    parsed = urlsplit(candidate)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return "That website address doesn't look valid."
    if not webbrowser.open(candidate):
        return "I couldn't open that website in the browser."
    logger.info("Opened website host %s", parsed.hostname)
    return f"Opening {parsed.hostname}."
