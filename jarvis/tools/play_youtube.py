"""YouTube search tool."""

from __future__ import annotations

import logging
import urllib.parse
import webbrowser
from typing import Any

from .registry import register_tool

logger = logging.getLogger(__name__)


@register_tool(
    "play_youtube",
    "Search YouTube and open the results in the default browser.",
    {
        "type": "object",
        "properties": {"query": {"type": "string", "minLength": 1}},
        "required": ["query"],
        "additionalProperties": False,
    },
)
def play_youtube(query: str, config: dict[str, Any]) -> str:
    """Open YouTube search results for a query."""
    query = query.strip()
    if not query or len(query) > 400:
        return "Please provide a shorter YouTube search."
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query)
    if not webbrowser.open(url):
        return "I couldn't open YouTube."
    logger.info("Opened YouTube search")
    return f"Searching YouTube for {query}."
