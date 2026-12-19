"""Swappable speech output using Edge TTS by default."""

from __future__ import annotations

import asyncio
import logging
import tempfile
from pathlib import Path
from typing import Any

from playsound3 import playsound

from .retry import with_rate_limit_retry

logger = logging.getLogger(__name__)


class TextToSpeech:
    """Speak text using a free Edge voice or optional Groq Orpheus."""

    def __init__(self, client: Any, config: dict[str, Any]) -> None:
        self.client = client
        self.config = config
        self.settings = config.get("groq", {})
        self.engine = str(self.settings.get("tts_engine", "")).lower()
        if self.engine not in {"edge", "groq"}:
            raise ValueError("Configure groq.tts_engine as 'edge' or 'groq'.")

    def speak(self, text: str) -> bool:
        """Speak one short sentence and return whether playback succeeded."""
        message = text.strip()
        if not message:
            return True
        try:
            if self.engine == "groq":
                self._speak_groq(message[:200])
            else:
                self._speak_edge(message)
            return True
        except Exception as error:
            logger.error("Speech output failed (%s)", type(error).__name__)
            return False

    def _speak_groq(self, text: str) -> None:
        """Generate a short Orpheus audio file and play it."""
        suffix = ".wav"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as audio_file:
            path = Path(audio_file.name)
        try:
            response = with_rate_limit_retry(
                lambda: self.client.audio.speech.create(
                    model=self.settings["tts_model"],
                    voice=self.settings["tts_voice"],
                    input=text,
                    response_format="wav",
                ),
                self.config,
            )
            response.write_to_file(str(path))
            playsound(str(path))
        finally:
            path.unlink(missing_ok=True)

    def _speak_edge(self, text: str) -> None:
        """Generate speech with Edge's no-key English voice."""
        import edge_tts

        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as audio_file:
            path = Path(audio_file.name)
        try:
            voice = self.settings["edge_voice"]
            asyncio.run(edge_tts.Communicate(text, voice).save(str(path)))
            playsound(str(path))
        finally:
            path.unlink(missing_ok=True)
