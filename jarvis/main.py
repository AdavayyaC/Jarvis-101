"""JARVIS command-line entry point."""

from __future__ import annotations

import argparse
import json
import logging
import queue
import sys
import threading
from typing import Any

from groq import Groq

from .brain import Brain
from .config import get_api_key, load_config
from .stt import SpeechToText
from .tools.reminders import set_speak_callback
from .tts import TextToSpeech


class JsonFormatter(logging.Formatter):
    """Format log records as compact JSON lines."""

    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "time": self.formatTime(record),
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
            },
            ensure_ascii=True,
        )


class SpeechQueue:
    """Play generated answer sentences concurrently with model streaming."""

    def __init__(self, tts: TextToSpeech) -> None:
        self.tts = tts
        self.items: queue.Queue[str | None] = queue.Queue()
        self.worker = threading.Thread(target=self._run, name="jarvis-speech", daemon=True)
        self.worker.start()

    def put(self, text: str) -> None:
        self.items.put(text)

    def drain(self) -> None:
        self.items.join()

    def close(self) -> None:
        self.drain()
        self.items.put(None)
        self.worker.join(timeout=3)

    def _run(self) -> None:
        while True:
            text = self.items.get()
            try:
                if text is None:
                    return
                if not self.tts.speak(text):
                    print(f"JARVIS (text fallback): {text}")
            finally:
                self.items.task_done()


def configure_logging() -> None:
    """Write structured logs to a local file and concise logs to the console."""
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    file_handler = logging.FileHandler("jarvis.log", encoding="utf-8")
    file_handler.setFormatter(JsonFormatter())
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    root.handlers.clear()
    root.addHandler(file_handler)
    root.addHandler(console_handler)


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="JARVIS voice assistant")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--text", action="store_true", help="Use text input/output only")
    modes.add_argument(
        "--push-to-talk",
        action="store_true",
        help="Press Enter to record one voice request (no wake-word monitoring)",
    )
    return parser.parse_args()


def _client() -> Groq:
    try:
        return Groq(api_key=get_api_key())
    except RuntimeError:
        raise
    except Exception:
        raise RuntimeError("The Groq client could not be initialized.") from None


def _run_text(brain: Brain) -> None:
    print("JARVIS text mode. Type 'quit' to exit.")
    set_speak_callback(lambda text: print(f"\nJARVIS: {text}"))
    try:
        while True:
            text = input("You: ").strip()
            if text.casefold() in {"quit", "exit"}:
                return
            if text:
                print(f"JARVIS: {brain.respond(text)}")
    except (EOFError, KeyboardInterrupt):
        return
    finally:
        set_speak_callback(None)


def _run_voice(config: dict[str, Any], brain: Brain, client: Groq, push_to_talk: bool) -> None:
    from .vad import record_until_silence
    from .wake import WakeWordDetector, play_listening_ding

    speech_queue = SpeechQueue(TextToSpeech(client, config))
    set_speak_callback(speech_queue.put)
    listener = None if push_to_talk else WakeWordDetector(config)
    mode = "Push-to-talk" if push_to_talk else "Wake-word"
    print(f"JARVIS {mode} mode active. Press Ctrl+C to exit.")
    try:
        while True:
            if push_to_talk:
                input("Press Enter when ready to speak...")
            else:
                listener.wait()
            play_listening_ding()
            audio = record_until_silence(config)
            if not audio:
                print("I didn't hear anything.")
                continue
            try:
                text = SpeechToText(client, config).transcribe(audio)
            except RuntimeError as error:
                print(f"JARVIS: {error}")
                continue
            if not text:
                continue
            print(f"You: {text}")
            answer = brain.respond(text)
            print(f"JARVIS: {answer}")
            speech_queue.drain()
    finally:
        set_speak_callback(None)
        speech_queue.close()


def main() -> int:
    """Run JARVIS in the selected interaction mode."""
    configure_logging()
    args = _arguments()
    try:
        config = load_config()
        client = _client()
    except (OSError, ValueError, RuntimeError) as error:
        print(f"JARVIS setup error: {error}", file=sys.stderr)
        return 2
    if args.text:
        _run_text(Brain(client, config))
        return 0
    try:
        _run_voice(
            config,
            Brain(client, config),
            client,
            push_to_talk=args.push_to_talk,
        )
    except KeyboardInterrupt:
        print("\nJARVIS shutting down.")
        return 0
    except RuntimeError as error:
        logging.getLogger(__name__).error("Voice mode stopped: %s", error)
        print(f"JARVIS: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
