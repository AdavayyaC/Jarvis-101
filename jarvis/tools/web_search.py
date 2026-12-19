"""Google web search tool."""

from __future__ import annotations

import logging
import urllib.parse
import webbrowser
from typing import Any

from .registry import register_tool

logger = logging.getLogger(__name__)


@register_tool(
    "web_search",
    "Open a Google search for a query in the default browser.",
    {
        "type": "object",
        "properties": {"query": {"type": "string", "minLength": 1}},
        "required": ["query"],
        "additionalProperties": False,
    },
)
def web_search(query: str, config: dict[str, Any]) -> str:
    """Open a browser search using a URL-encoded query."""
    query = query.strip()
    if not query or len(query) > 400:
        return "Please provide a shorter search query."
    url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(query)
    if not webbrowser.open(url):
        return "I couldn't open the browser for that search."
    logger.info("Opened a web search")
    return f"Searching the web for {query}."
