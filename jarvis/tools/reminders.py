"""Shared timer notification callback and scheduler."""

from __future__ import annotations

import logging
import threading
from typing import Callable

logger = logging.getLogger(__name__)
_speak_callback: Callable[[str], None] | None = None


def set_speak_callback(callback: Callable[[str], None] | None) -> None:
    """Set the callback used to announce completed timers."""
    global _speak_callback
    _speak_callback = callback


def schedule(seconds: int, message: str) -> None:
    """Schedule an asynchronous spoken notification."""
    def notify() -> None:
        logger.info("Timer or reminder completed")
        if _speak_callback is not None:
            _speak_callback(message)
        else:
            logger.warning("Notification completed without an active speech output")

    timer = threading.Timer(seconds, notify)
    timer.daemon = True
    timer.start()
