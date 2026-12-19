"""Explicit registry for the assistant's callable tools."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Callable

logger = logging.getLogger(__name__)
ToolFunction = Callable[..., str]
_TOOLS: dict[str, "Tool"] = {}


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    function: ToolFunction

    def definition(self) -> dict[str, Any]:
        """Return the OpenAI-compatible JSON schema definition."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    def invoke(self, arguments: dict[str, Any], config: dict[str, Any]) -> str:
        properties = self.parameters.get("properties", {})
        allowed = set(properties)
        required = set(self.parameters.get("required", []))
        if not isinstance(arguments, dict):
            return "I couldn't use that tool because its arguments were invalid."
        if set(arguments) - allowed or required - set(arguments):
            return "I couldn't use that tool because its arguments were invalid."
        if any(
            not self._valid_value(properties[name], value)
            for name, value in arguments.items()
        ):
            return "I couldn't use that tool because its arguments were invalid."
        try:
            logger.info("Executing tool %s", self.name)
            result = self.function(config=config, **arguments)
            return str(result)
        except Exception:
            logger.exception("Tool %s failed", self.name)
            return "Sorry, I couldn't complete that action right now."

    @staticmethod
    def _valid_value(schema: dict[str, Any], value: Any) -> bool:
        expected = schema.get("type")
        if expected == "string" and not isinstance(value, str):
            return False
        if expected == "integer" and (not isinstance(value, int) or isinstance(value, bool)):
            return False
        if expected == "number" and (
            not isinstance(value, (int, float)) or isinstance(value, bool)
        ):
            return False
        if expected == "boolean" and not isinstance(value, bool):
            return False
        if expected == "object" and not isinstance(value, dict):
            return False
        if expected == "array" and not isinstance(value, list):
            return False
        if "enum" in schema and value not in schema["enum"]:
            return False
        if isinstance(value, (str, list)):
            if len(value) < schema.get("minLength", schema.get("minItems", 0)):
                return False
            if len(value) > schema.get("maxLength", schema.get("maxItems", float("inf"))):
                return False
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if value < schema.get("minimum", float("-inf")):
                return False
            if value > schema.get("maximum", float("inf")):
                return False
        return True


def register_tool(
    name: str, description: str, parameters: dict[str, Any]
) -> Callable[[ToolFunction], ToolFunction]:
    """Register a function with a model-visible JSON schema."""

    def decorator(function: ToolFunction) -> ToolFunction:
        if name in _TOOLS:
            raise ValueError(f"Tool {name!r} is already registered.")
        _TOOLS[name] = Tool(name, description, parameters, function)
        return function

    return decorator


def get_tool(name: str) -> Tool | None:
    """Look up one explicitly registered tool."""
    return _TOOLS.get(name)


def get_tools() -> list[Tool]:
    """Return tools in stable registration order."""
    return list(_TOOLS.values())


def arguments_json(arguments: dict[str, Any]) -> str:
    """Serialize a tool result payload for the Groq conversation."""
    return json.dumps(arguments, ensure_ascii=False)
