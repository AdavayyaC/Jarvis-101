"""News headline tool using Google News RSS."""

from __future__ import annotations

import logging
from typing import Any

import feedparser
import requests

from .registry import register_tool

logger = logging.getLogger(__name__)
_TIMEOUT = 8


@register_tool(
    "get_news",
    "Get recent headlines from Google News RSS.",
    {
        "type": "object",
        "properties": {"topic": {"type": "string", "minLength": 1}},
        "required": ["topic"],
        "additionalProperties": False,
    },
)
def get_news(topic: str, config: dict[str, Any]) -> str:
    """Fetch a small set of headlines from an RSS feed."""
    topic = topic.strip()
    if not topic or len(topic) > 120:
        return "Please provide a shorter news topic."
    url = (
        "https://news.google.com/rss/search?q="
        + requests.utils.quote(topic)
        + "&hl=en&gl=US&ceid=US:en"
    )
    try:
        response = requests.get(url, timeout=_TIMEOUT, headers={"User-Agent": "JARVIS/1.0"})
        response.raise_for_status()
        feed = feedparser.parse(response.content)
        headlines = [
            f"{index}. {entry.title}"
            for index, entry in enumerate(feed.entries[:5], start=1)
            if getattr(entry, "title", "")
        ]
    except (requests.RequestException, ValueError):
        logger.exception("News request failed")
        return "Sorry, I couldn't retrieve the news right now."
    if not headlines:
        return f"I couldn't find recent headlines for {topic}."
    logger.info("Retrieved news headlines")
    return "Recent headlines: " + " ".join(headlines)
