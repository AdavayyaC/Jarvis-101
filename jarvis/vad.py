"""Low-cost local voice activity detection and short recording capture."""

from __future__ import annotations

import io
import logging
import time
import wave

import sounddevice as sd
import webrtcvad

logger = logging.getLogger(__name__)


def record_until_silence(config: dict[str, Any]) -> bytes:
    """Record 16 kHz mono PCM after speech begins and stop after silence."""
    settings = config.get("audio", {})
    sample_rate = int(settings.get("sample_rate", 16000))
    channels = int(settings.get("channels", 1))
    frame_ms = int(settings.get("frame_ms", 20))
    frame_samples = sample_rate * frame_ms // 1000
    vad = webrtcvad.Vad(int(settings.get("vad_aggressiveness", 2)))
    silence_limit = max(1, int(settings.get("silence_seconds", 0.8) * 1000 / frame_ms))
    start_timeout = float(settings.get("speech_start_timeout", 8))
    max_duration = float(settings.get("max_record_seconds", 12))
    frames: list[bytes] = []
    started_at = time.monotonic()
    speech_started = False
    silence_frames = 0
    logger.info("Listening for speech")
    try:
        with sd.RawInputStream(
            samplerate=sample_rate,
            blocksize=frame_samples,
            dtype="int16",
            channels=channels,
        ) as stream:
            while time.monotonic() - started_at < max_duration:
                if not speech_started and time.monotonic() - started_at > start_timeout:
                    return b""
                raw, overflowed = stream.read(frame_samples)
                if overflowed:
                    logger.warning("Microphone input overflowed")
                frame = bytes(raw)
                if len(frame) != frame_samples * 2:
                    continue
                is_speech = vad.is_speech(frame, sample_rate)
                if is_speech:
                    speech_started = True
                    silence_frames = 0
                    frames.append(frame)
                elif speech_started:
                    frames.append(frame)
                    silence_frames += 1
                    if silence_frames >= silence_limit:
                        break
    except (sd.PortAudioError, OSError) as error:
        logger.error("Microphone capture failed (%s)", type(error).__name__)
        raise RuntimeError(
            "I couldn't access the microphone. Check its connection and permissions."
        ) from None
    if not frames:
        return b""
    output = io.BytesIO()
    with wave.open(output, "wb") as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(b"".join(frames))
    audio = output.getvalue()
    logger.info("Captured speech audio (%d bytes)", len(audio))
    return audio
