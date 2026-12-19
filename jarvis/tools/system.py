"""Non-destructive, explicitly enumerated system controls."""

from __future__ import annotations

import ctypes
import logging
import platform
from pathlib import Path
from typing import Any

import mss

from .registry import register_tool

logger = logging.getLogger(__name__)
_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {
            "type": "string",
            "enum": ["volume_up", "volume_down", "mute", "screenshot", "lock_screen"],
        }
    },
    "required": ["action"],
    "additionalProperties": False,
}


@register_tool(
    "system_control",
    "Perform a supported non-destructive control: volume, screenshot, or lock screen.",
    _SCHEMA,
)
def system_control(action: str, config: dict[str, Any]) -> str:
    """Run one supported system control; shutdown and deletion are unavailable."""
    try:
        if action in {"volume_up", "volume_down", "mute"}:
            if platform.system() != "Windows":
                return "Volume controls are currently supported on Windows only."
            from pycaw.pycaw import AudioUtilities

            device = AudioUtilities.GetSpeakers()
            volume = device.EndpointVolume
            if action == "mute":
                volume.SetMute(not bool(volume.GetMute()), None)
                return "Toggled mute."
            current = float(volume.GetMasterVolumeLevelScalar())
            delta = 0.05 if action == "volume_up" else -0.05
            volume.SetMasterVolumeLevelScalar(max(0.0, min(1.0, current + delta)), None)
            return "Volume adjusted."

        if action == "screenshot":
            directory = Path(config.get("paths", {}).get("screenshots", "screenshots"))
            directory.mkdir(parents=True, exist_ok=True)
            path = directory / "jarvis-screenshot.png"
            with mss.mss() as capture:
                capture.shot(output=str(path))
            logger.info("Saved screenshot to %s", path)
            return "Screenshot saved."

        if action == "lock_screen":
            if platform.system() == "Windows":
                ctypes.windll.user32.LockWorkStation()
            elif platform.system() == "Darwin":
                import subprocess

                subprocess.Popen(
                    ["/System/Library/CoreServices/Menu Extras/User.menu/Contents/Resources/CGSession", "-suspend"],
                    shell=False,
                )
            elif platform.system() == "Linux":
                import subprocess

                subprocess.Popen(["loginctl", "lock-session"], shell=False)
            else:
                return "Lock screen is not supported on this operating system."
            return "Locking the screen."
    except (OSError, ImportError, AttributeError, RuntimeError):
        logger.exception("System control failed for action %s", action)
        return "Sorry, I couldn't complete that system control."
    return "That system control isn't available."
