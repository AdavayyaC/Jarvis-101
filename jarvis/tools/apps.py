"""Applications explicitly allowlisted in config.yaml."""

from __future__ import annotations

import logging
import platform
import subprocess
from typing import Any

from .registry import register_tool

logger = logging.getLogger(__name__)
_SCHEMA = {
    "type": "object",
    "properties": {"name": {"type": "string", "description": "Allowlisted app name"}},
    "required": ["name"],
    "additionalProperties": False,
}


@register_tool("open_app", "Open an application from the local allowlist.", _SCHEMA)
def open_app(name: str, config: dict[str, Any]) -> str:
    """Launch a configured application without invoking a shell."""
    apps = config.get("apps", {})
    match = next((key for key in apps if key.casefold() == name.strip().casefold()), None)
    if match is None:
        return f"{name} isn't in the configured app allowlist."
    command = apps[match]
    if isinstance(command, dict):
        os_name = platform.system().lower()
        command = command.get(os_name)
        if command is None:
            return f"{match} isn't configured for this operating system."
    if isinstance(command, str):
        command = [command]
    if not isinstance(command, list) or not command or not all(
        isinstance(part, str) and part for part in command
    ):
        logger.error("Invalid command configuration for app %s", match)
        return f"I couldn't open {match} because its local configuration is invalid."
    try:
        subprocess.Popen(command, shell=False)
    except (OSError, ValueError):
        logger.exception("Unable to launch allowlisted app %s", match)
        return f"I couldn't open {match}. Check that it is installed and on your PATH."
    logger.info("Started allowlisted app %s", match)
    return f"Opening {match}."
