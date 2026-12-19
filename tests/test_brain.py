from __future__ import annotations

from types import SimpleNamespace

import httpx
from groq import RateLimitError

import jarvis.brain as brain_module
from jarvis.brain import Brain
from jarvis.tools import get_tools


def _chunk(content=None, tool_calls=None):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                delta=SimpleNamespace(content=content, tool_calls=tool_calls or [])
            )
        ]
    )


class FakeCompletions:
    def __init__(self, streams):
        self.streams = iter(streams)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        result = next(self.streams)
        if isinstance(result, Exception):
            raise result
        return result


def _function_call(name, arguments, call_id="call-1"):
    return SimpleNamespace(
        index=0,
        id=call_id,
        function=SimpleNamespace(name=name, arguments=arguments),
    )


def test_routes_a_registered_tool_and_streams_final_answer():
    completions = FakeCompletions(
        [
            [_chunk(tool_calls=[_function_call("get_time_and_date", "{}")])],
            [_chunk("It is "), _chunk("the current local time.")],
        ]
    )
    client = SimpleNamespace(
        chat=SimpleNamespace(completions=completions)
    )
    config = {
        "assistant": {"system_prompt": "Test assistant"},
        "conversation": {"max_tool_rounds": 2},
        "groq": {"chat_model": "openai/gpt-oss-20b", "max_retries": 0},
    }
    spoken = []

    answer = Brain(client, config, on_sentence=spoken.append).respond("What time is it?")

    assert answer == "It is the current local time."
    assert spoken == ["It is the current local time."]
    assert len(completions.calls) == 2
    assert completions.calls[0]["stream"] is True
    assert {item["function"]["name"] for item in completions.calls[0]["tools"]} == {
        tool.name for tool in get_tools()
    }
    assert completions.calls[1]["messages"][-2]["role"] == "tool"


def test_rejects_unregistered_tool_without_execution():
    client = SimpleNamespace()
    brain = Brain(client, {"conversation": {}})

    result = brain._run_tool(
        {"name": "execute_shell", "arguments": "{}", "id": "call-unsafe"}
    )

    assert result == "That action is not available."


def test_invalid_tool_arguments_are_rejected():
    client = SimpleNamespace()
    brain = Brain(client, {"conversation": {}})

    result = brain._run_tool(
        {
            "name": "open_app",
            "arguments": '{"name":"Chrome","command":"whoami"}',
            "id": "call-invalid",
        }
    )

    assert result == "I couldn't use that tool because its arguments were invalid."


def test_stream_speaks_first_sentence_before_generation_finishes():
    spoken = []

    def response_stream():
        yield _chunk("First sentence. ")
        assert spoken == ["First sentence."]
        yield _chunk("Second sentence.")

    completions = FakeCompletions([response_stream()])
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    config = {
        "groq": {"chat_model": "openai/gpt-oss-20b", "max_retries": 0},
        "conversation": {},
    }

    answer = Brain(client, config, on_sentence=spoken.append).respond("Say two things")

    assert answer == "First sentence. Second sentence."
    assert spoken == ["First sentence.", "Second sentence."]


def test_rate_limit_retries_with_exponential_backoff(monkeypatch):
    response = httpx.Response(429, request=httpx.Request("POST", "https://api.groq.com"))
    rate_limit = RateLimitError("rate limited", response=response, body={})
    completions = FakeCompletions([rate_limit, [_chunk("Recovered.")]])
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    delays = []
    monkeypatch.setattr(brain_module.time, "sleep", delays.append)
    config = {
        "groq": {
            "chat_model": "openai/gpt-oss-20b",
            "max_retries": 1,
            "retry_base_seconds": 0.25,
        },
        "conversation": {},
    }

    assert Brain(client, config).respond("Try again") == "Recovered."
    assert len(completions.calls) == 2
    assert delays == [0.25]


def test_conversation_memory_expires_after_configured_idle_period(monkeypatch):
    clock = [10.0]
    monkeypatch.setattr(brain_module.time, "monotonic", lambda: clock[0])
    completions = FakeCompletions([[_chunk("First.")], [_chunk("Fresh memory.")]])
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    config = {
        "groq": {"chat_model": "openai/gpt-oss-20b", "max_retries": 0},
        "conversation": {"memory_seconds": 120},
    }
    brain = Brain(client, config)

    brain.respond("Remember this")
    clock[0] = 131.0
    brain.respond("New topic")

    request_messages = completions.calls[1]["messages"]
    assert not any(message.get("content") == "Remember this" for message in request_messages)
    assert any(message.get("content") == "New topic" for message in request_messages)
