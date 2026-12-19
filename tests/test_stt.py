from __future__ import annotations

from types import SimpleNamespace

import httpx
from groq import RateLimitError

from jarvis.stt import SpeechToText


def test_stt_retries_rate_limited_transcription(monkeypatch):
    response = httpx.Response(429, request=httpx.Request("POST", "https://api.groq.com"))
    rate_limit = RateLimitError("rate limited", response=response, body={})
    calls = []

    def transcribe(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            raise rate_limit
        return "Turn on the lights."

    client = SimpleNamespace(
        audio=SimpleNamespace(
            transcriptions=SimpleNamespace(create=transcribe)
        )
    )
    delays = []
    monkeypatch.setattr("jarvis.retry.time.sleep", delays.append)
    stt = SpeechToText(
        client,
        {"groq": {"stt_model": "whisper-large-v3-turbo", "max_retries": 1}},
    )

    assert stt.transcribe(b"short wav bytes") == "Turn on the lights."
    assert len(calls) == 2
    assert calls[0]["model"] == "whisper-large-v3-turbo"
    assert delays == [1]
