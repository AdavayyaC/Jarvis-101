"""Groq chat, streaming, whitelisted tool routing, and short-lived memory."""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any, Callable, Iterator

from groq import APIStatusError, RateLimitError

from .tools import get_tool, get_tools
from .tools.registry import arguments_json

logger = logging.getLogger(__name__)
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_FRIENDLY_FAILURE = "I'm having trouble reaching my assistant service right now."


def _value(obj: Any, key: str, default: Any = None) -> Any:
    return obj.get(key, default) if isinstance(obj, dict) else getattr(obj, key, default)


class Brain:
    """Manage a bounded conversation and execute only registered tools."""

    def __init__(
        self,
        client: Any,
        config: dict[str, Any],
        on_sentence: Callable[[str], None] | None = None,
    ) -> None:
        self.client = client
        self.config = config
        self.on_sentence = on_sentence
        self.messages: list[dict[str, Any]] = []
        self.last_activity = 0.0
        conversation = config.get("conversation", {})
        self.memory_seconds = int(conversation.get("memory_seconds", 120))
        self.max_messages = int(conversation.get("max_messages", 12))
        self.max_tool_rounds = int(conversation.get("max_tool_rounds", 3))

    def respond(self, user_text: str) -> str:
        """Answer a user message and stream completed sentences to the callback."""
        text = user_text.strip()
        if not text:
            return ""
        now = time.monotonic()
        if self.last_activity and now - self.last_activity > self.memory_seconds:
            self.messages.clear()
        self.last_activity = now
        if not self.messages:
            self.messages.append(
                {
                    "role": "system",
                    "content": self.config.get("assistant", {}).get(
                        "system_prompt", "You are a concise, helpful assistant."
                    ),
                }
            )
        self.messages.append({"role": "user", "content": text})
        final_text = ""
        try:
            tool_rounds = 0
            while True:
                allow_tools = tool_rounds < self.max_tool_rounds
                response, streamed_text = self._stream_completion(allow_tools=allow_tools)
                calls = response.get("tool_calls", [])
                if not calls:
                    final_text = streamed_text.strip()
                    break
                if not allow_tools:
                    logger.warning("Model requested tools after reaching the tool-call limit")
                    final_text = "I couldn't complete that request safely."
                    self._emit_sentence(final_text)
                    break
                self.messages.append(
                    {
                        "role": "assistant",
                        "content": response.get("content") or None,
                        "tool_calls": [
                            {
                                "id": call["id"],
                                "type": "function",
                                "function": {
                                    "name": call["name"],
                                    "arguments": call["arguments"],
                                },
                            }
                            for call in calls
                        ],
                    }
                )
                for call in calls:
                    result = self._run_tool(call)
                    self.messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call["id"],
                            "name": call["name"],
                            "content": arguments_json({"result": result}),
                        }
                    )
                tool_rounds += 1
            if not final_text:
                final_text = _FRIENDLY_FAILURE
                self._emit_sentence(final_text)
            self.messages.append({"role": "assistant", "content": final_text})
        except Exception as error:
            logger.error("Groq interaction failed (%s)", type(error).__name__)
            final_text = _FRIENDLY_FAILURE
            self._emit_sentence(final_text)
            self.messages.append({"role": "assistant", "content": final_text})
        self._trim_messages()
        self.last_activity = time.monotonic()
        return final_text

    def _stream_completion(self, allow_tools: bool = True) -> tuple[dict[str, Any], str]:
        """Consume a streamed completion, assembling tool-call fragments."""
        model = self.config.get("groq", {}).get("chat_model")
        if not model:
            raise ValueError("Configure groq.chat_model in config.yaml.")
        fallback_model = self.config.get("groq", {}).get("fallback_chat_model")
        attempts = max(0, int(self.config.get("groq", {}).get("max_retries", 3)))
        base_delay = max(0.1, float(self.config.get("groq", {}).get("retry_base_seconds", 1)))
        for model_index, selected_model in enumerate(
            [model] + ([fallback_model] if fallback_model and fallback_model != model else [])
        ):
            for attempt in range(attempts + 1):
                try:
                    stream = self.client.chat.completions.create(
                        model=selected_model,
                        messages=self.messages,
                        tools=[tool.definition() for tool in get_tools()] if allow_tools else [],
                        tool_choice="auto" if allow_tools else "none",
                        stream=True,
                    )
                    return self._consume_stream(stream)
                except Exception as error:
                    if self._is_rate_limit(error) and attempt < attempts:
                        delay = base_delay * (2**attempt)
                        logger.warning("Groq rate limited; retrying after %.1f seconds", delay)
                        time.sleep(delay)
                        continue
                    if self._is_rate_limit(error) and model_index == 0 and fallback_model:
                        logger.warning("Primary Groq model rate limited; trying configured fallback")
                        break
                    raise
        return {}, ""

    def _consume_stream(self, stream: Iterator[Any]) -> tuple[dict[str, Any], str]:
        content_parts: list[str] = []
        tool_calls: dict[int, dict[str, str]] = {}
        sentence_buffer = ""
        for chunk in stream:
            choices = _value(chunk, "choices", [])
            if not choices:
                continue
            delta = _value(choices[0], "delta", {})
            text = _value(delta, "content")
            if text:
                content_parts.append(text)
                sentence_buffer += text
                sentences = _SENTENCE_END.split(sentence_buffer)
                for sentence in sentences[:-1]:
                    if sentence.strip():
                        self._emit_sentence(sentence.strip())
                sentence_buffer = sentences[-1]
            for call_delta in _value(delta, "tool_calls", []) or []:
                index = int(_value(call_delta, "index", 0))
                call = tool_calls.setdefault(index, {"id": "", "name": "", "arguments": ""})
                call["id"] += _value(call_delta, "id", "") or ""
                function = _value(call_delta, "function", {})
                call["name"] += _value(function, "name", "") or ""
                call["arguments"] += _value(function, "arguments", "") or ""
        content = "".join(content_parts)
        if content and not tool_calls and sentence_buffer.strip():
            self._emit_sentence(sentence_buffer.strip())
        complete_calls: list[dict[str, str]] = []
        for call in tool_calls.values():
            if call["id"] and call["name"]:
                complete_calls.append(call)
        return {"content": content, "tool_calls": complete_calls}, content

    def _run_tool(self, call: dict[str, str]) -> str:
        """Validate model output and invoke one explicitly registered tool."""
        tool = get_tool(call["name"])
        if tool is None:
            logger.warning("Rejected unregistered tool call")
            return "That action is not available."
        try:
            arguments = json.loads(call["arguments"] or "{}")
        except json.JSONDecodeError:
            return "I couldn't use that tool because its arguments were invalid."
        return tool.invoke(arguments, self.config)

    def _emit_sentence(self, sentence: str) -> None:
        if self.on_sentence:
            try:
                self.on_sentence(sentence)
            except Exception:
                logger.exception("Speech queue rejected a sentence")

    def _trim_messages(self) -> None:
        """Keep complete user/assistant turns, omitting temporary tool transcripts."""
        if not self.messages:
            return
        system = self.messages[0]
        conversation = [
            message
            for message in self.messages[1:]
            if message.get("role") == "user"
            or (message.get("role") == "assistant" and not message.get("tool_calls"))
        ]
        self.messages = [system] + conversation[-self.max_messages :]

    @staticmethod
    def _is_rate_limit(error: Exception) -> bool:
        return isinstance(error, RateLimitError) or (
            isinstance(error, APIStatusError) and getattr(error, "status_code", None) == 429
        )
