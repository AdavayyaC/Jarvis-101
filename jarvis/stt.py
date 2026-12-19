"""Groq-hosted speech transcription."""

from __future__ import annotations

import logging
from typing import Any

from groq import RateLimitError

from .retry import with_rate_limit_retry

logger = logging.getLogger(__name__)


class SpeechToText:
    """Transcribe short audio clips through Groq Whisper."""

    def __init__(self, client: Any, config: dict[str, Any]) -> None:
        self.client = client
        self.config = config
        self.model = config.get("groq", {}).get("stt_model")
        if not self.model:
            raise ValueError("Configure groq.stt_model in config.yaml.")

    def transcribe(self, audio: bytes) -> str:
        """Return transcribed text; never persist the recording to disk."""
        if not audio:
            return ""
        try:
            result = with_rate_limit_retry(
                lambda: self.client.audio.transcriptions.create(
                    file=("jarvis.wav", audio, "audio/wav"),
                    model=self.model,
                    language="en",
                    response_format="text",
                ),
                self.config,
            )
        except RateLimitError:
            logger.warning("Groq transcription rate limit reached")
            raise RuntimeError("The transcription service is busy. Please try again shortly.")
        except Exception as error:
            logger.error("Groq transcription failed (%s)", type(error).__name__)
            raise RuntimeError("I couldn't transcribe that audio. Please try again.") from None
        text = result if isinstance(result, str) else getattr(result, "text", "")
        return text.strip()
