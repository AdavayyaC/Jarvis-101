"""Configuration loading and environment validation."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent


def load_config(path: Path | str | None = None) -> dict[str, Any]:
    """Load YAML configuration and environment variables from the project root."""
    load_dotenv(ROOT_DIR / ".env")
    config_path = Path(path) if path else ROOT_DIR / "config.yaml"
    with config_path.open("r", encoding="utf-8") as config_file:
        config = yaml.safe_load(config_file)
    if not isinstance(config, dict):
        raise ValueError(f"Configuration at {config_path} must be a YAML mapping.")
    groq_config = config.get("groq")
    if not isinstance(groq_config, dict):
        raise ValueError("Configuration must contain a 'groq' mapping.")
    required = ("chat_model", "stt_model", "tts_engine")
    missing = [key for key in required if not groq_config.get(key)]
    if missing:
        raise ValueError(f"Missing Groq configuration: {', '.join(missing)}.")
    engine = str(groq_config["tts_engine"]).lower()
    if engine == "edge" and not groq_config.get("edge_voice"):
        raise ValueError("Set groq.edge_voice when using Edge TTS.")
    if engine == "groq" and not all(
        groq_config.get(key) for key in ("tts_model", "tts_voice")
    ):
        raise ValueError("Set groq.tts_model and groq.tts_voice when using Groq TTS.")
    if engine not in {"edge", "groq"}:
        raise ValueError("groq.tts_engine must be either 'edge' or 'groq'.")
    return config


def get_api_key() -> str:
    """Return a validated Groq key without exposing its value."""
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        raise RuntimeError(
            "GROQ_API_KEY is missing. Add your key to the project .env file."
        )
    if len(key) < 20 or any(character.isspace() for character in key):
        raise RuntimeError("GROQ_API_KEY does not look valid; check your .env file.")
    return key
