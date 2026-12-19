"""Stock quote tool using Yahoo Finance."""

from __future__ import annotations

import logging
from typing import Any

import yfinance as yf

from .registry import register_tool

logger = logging.getLogger(__name__)


@register_tool(
    "get_stock_price",
    "Get the latest available stock quote from Yahoo Finance.",
    {
        "type": "object",
        "properties": {"ticker": {"type": "string", "minLength": 1, "maxLength": 12}},
        "required": ["ticker"],
        "additionalProperties": False,
    },
)
def get_stock_price(ticker: str, config: dict[str, Any]) -> str:
    """Retrieve a quote for a basic ticker symbol."""
    symbol = ticker.strip().upper()
    if not symbol or len(symbol) > 12 or not all(
        character.isalnum() or character in ".-" for character in symbol
    ):
        return "Please provide a valid stock ticker."
    try:
        info = yf.Ticker(symbol).fast_info
        price = info.get("lastPrice")
        currency = info.get("currency", "")
        if price is None:
            return f"I couldn't find a current quote for {symbol}."
        logger.info("Retrieved stock quote")
        return f"{symbol} is trading at {price} {currency}."
    except Exception:
        logger.exception("Stock quote lookup failed")
        return "Sorry, I couldn't retrieve the stock quote right now."
