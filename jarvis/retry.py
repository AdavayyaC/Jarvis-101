"""Shared exponential backoff for Groq requests that receive HTTP 429."""

from __future__ import annotations

import logging
import time
from typing import Any, Callable, TypeVar

from groq import RateLimitError

logger = logging.getLogger(__name__)
Result = TypeVar("Result")


def with_rate_limit_retry(operation: Callable[[], Result], config: dict[str, Any]) -> Result:
    """Retry a Groq operation on rate limits, then propagate its final error."""
    settings = config.get("groq", {})
    retries = max(0, int(settings.get("max_retries", 3)))
    base_delay = max(0.1, float(settings.get("retry_base_seconds", 1)))
    for attempt in range(retries + 1):
        try:
            return operation()
        except RateLimitError:
            if attempt >= retries:
                raise
            delay = base_delay * (2**attempt)
            logger.warning("Groq rate limited; retrying after %.1f seconds", delay)
            time.sleep(delay)
    raise RuntimeError("Groq retry loop ended unexpectedly.")
