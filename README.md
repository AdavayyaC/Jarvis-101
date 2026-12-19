# JARVIS

A lightweight laptop voice assistant. Wake-word detection and voice activity
detection run locally; transcription and chat use Groq's hosted API. No local
LLM or local speech-recognition model is used.

## Setup (Windows)

1. Install Python 3.10+ and a working microphone/audio driver.
2. Create and activate a virtual environment:

   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

3. Create a Groq API key at [console.groq.com/keys](https://console.groq.com/keys).
   If `.env` does not exist, create it from `.env.example`, then edit it and set
   `GROQ_API_KEY`. Do not share or commit `.env`.
4. Start in text mode first:

   ```powershell
   python -m jarvis.main --text
   ```

   Push-to-talk recording is available with:

   ```powershell
   python -m jarvis.main --push-to-talk
   ```

   The default mode listens for “hey Jarvis”.

The first wake-word run downloads OpenWakeWord's small pre-trained ONNX model
and feature models.
Microphone permissions are required for both voice modes.

## Models, costs, and configuration

Model IDs and voice settings are in `config.yaml`. Choices were checked against
Groq's current [model catalog](https://console.groq.com/docs/models),
[tool-use documentation](https://console.groq.com/docs/tool-use),
[speech-to-text docs](https://console.groq.com/docs/speech-to-text), and
[text-to-speech docs](https://console.groq.com/docs/text-to-speech):

- Chat/tool calling: `openai/gpt-oss-20b` (developer-plan listing ~1,000 tokens/s,
  function calling supported). An optional fallback is disabled by default to
  avoid extra usage; set `fallback_chat_model: openai/gpt-oss-120b` if desired.
- Speech recognition: `whisper-large-v3-turbo` (Groq documents it as the faster,
  lower-cost Whisper model).
- TTS defaults to Edge `en-GB-RyanNeural`, avoiding Groq's metered Orpheus TTS.
  Set `groq.tts_engine: groq` to opt in to Orpheus; Groq documents its TTS as
  priced per million characters.

Groq lists a $0 Free plan for build/test, but model pages also publish metered
prices: GPT OSS 20B is currently $0.17/M input and $0.36/M output tokens,
Whisper Turbo is $0.04/audio hour, and Orpheus TTS is $22/M characters. Free
plan availability/quotas are account-specific. Check your
[Groq limits](https://console.groq.com/settings/limits) before use and do not
upgrade or enable paid usage if you require a strict $0 ceiling. The optional
second chat model is disabled by default to avoid extra usage. Edge TTS also
requires an internet connection.

Other `config.yaml` settings control the wake threshold, VAD silence timeout,
conversation expiry, retry policy, notes/screenshot paths, and app allowlist.
The model cannot choose arbitrary executable commands: `open_app` only starts
commands listed under `apps` for the current OS.

## How it works

Idle wake-word detector → local VAD capture (maximum 12 seconds) → Groq Whisper
transcription → streamed Groq chat/tool routing → local whitelisted tool →
streamed spoken response → idle. Short conversation memory expires after two
minutes without activity. Audio clips are held in memory and sent to Groq; they
are not written to disk.

## Whitelisted tools

- `open_app`, `web_search`, `open_website`, `play_youtube`
- `get_weather` (Open-Meteo), `get_news` (Google News RSS),
  `get_stock_price` (Yahoo Finance), `get_time_and_date`
- `system_control`: volume up/down/mute, screenshot, lock screen. Shutdown,
  restart, and delete actions are not exposed.
- `set_timer`, `set_reminder`, `take_note`, `read_notes`

Tools are registered in `jarvis/tools/` with an explicit JSON schema. To add one,
create a module there, define a function decorated with `@register_tool(name,
description, schema)`, and import that module in `jarvis/tools/__init__.py`.
Keep the function arguments constrained by its schema and never pass model
content to a shell.

## Tests

```powershell
pytest
```

Tool-routing tests use a mocked Groq client and do not require a key or network.

## Troubleshooting

- **Missing key:** confirm `.env` exists beside `config.yaml` and contains
  `GROQ_API_KEY=...`; restart JARVIS after changing it.
- **Invalid key / network / 429:** verify the key in the Groq console and
  connectivity. JARVIS retries rate limits with exponential backoff and gives
  a spoken fallback rather than exiting.
- **No microphone / permissions:** check the Windows microphone privacy setting
  and that the correct input device is available to PortAudio/sounddevice.
- **Wake model unavailable:** verify internet access for its initial download;
  test the microphone and Groq path first with `--text` or `--push-to-talk`.
- **App does not open:** the configured executable must be on `PATH`; edit only
  the appropriate OS entry in the `apps` allowlist.
- **TTS unavailable:** check internet access. Set `tts_engine: edge` to use the
  default voice; optional Groq Orpheus TTS is metered.
