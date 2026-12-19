"""Local OpenWakeWord detection for the configured JARVIS phrase."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import sounddevice as sd

logger = logging.getLogger(__name__)


class WakeWordDetector:
    """Continuously monitor a microphone for the local hey_jarvis model."""

    def __init__(self, config: dict[str, Any]) -> None:
        settings = config.get("audio", {})
        try:
            import openwakeword
            from openwakeword.model import Model
            from openwakeword.utils import download_models

            model_name = settings["wake_model"]
            model_asset = (
                model_name if "_v" in model_name else f"{model_name}_v0.1"
            )
            model_path = openwakeword.MODELS.get(model_name, {}).get("model_path", "")
            if not model_path or not Path(model_path.replace(".tflite", ".onnx")).exists():
                download_models(model_names=[model_asset])
            self.model = Model(wakeword_models=[model_name], inference_framework="onnx")
        except Exception as error:
            logger.error("Wake-word model could not be loaded (%s)", type(error).__name__)
            raise RuntimeError(
                "The local hey_jarvis wake-word model couldn't be loaded. "
                "Check the installation and internet connection for its first download."
            ) from None
        self.sample_rate = int(settings["wake_sample_rate"])
        self.threshold = float(settings["wake_threshold"])

    def wait(self) -> None:
        """Block until wake word is detected or microphone access fails."""
        frame_samples = 1280
        logger.info("Wake-word listener is active")
        try:
            with sd.RawInputStream(
                samplerate=self.sample_rate,
                blocksize=frame_samples,
                dtype="int16",
                channels=1,
            ) as stream:
                while True:
                    raw, overflowed = stream.read(frame_samples)
                    if overflowed:
                        logger.warning("Wake-word microphone input overflowed")
                    audio = np.frombuffer(raw, dtype=np.int16)
                    scores = self.model.predict(audio)
                    score = max(
                        (float(np.max(value)) for value in scores.values()),
                        default=0.0,
                    )
                    if score >= self.threshold:
                        logger.info("Wake word detected")
                        self.model.reset()
                        return
        except (sd.PortAudioError, OSError) as error:
            logger.error("Wake-word microphone failed (%s)", type(error).__name__)
            raise RuntimeError(
                "I couldn't access the microphone. Check its connection and permissions."
            ) from None


def play_listening_ding() -> None:
    """Play a short local chime without involving a network service."""
    import sounddevice as sd

    sample_rate = 16000
    duration = 0.14
    times = np.arange(int(sample_rate * duration), dtype=np.float32) / sample_rate
    tone = 0.12 * np.sin(2 * np.pi * 880 * times)
    envelope = np.exp(-times * 18)
    try:
        sd.play((tone * envelope).astype(np.float32), sample_rate, blocking=True)
    except (sd.PortAudioError, OSError) as error:
        logger.error("Listening chime playback failed (%s)", type(error).__name__)
