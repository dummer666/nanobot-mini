from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from openai import OpenAI


@dataclass
class ToolCallRequest:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMResponse:
    content: str | None
    assistant_message: dict[str, Any]
    tool_calls: list[ToolCallRequest] = field(default_factory=list)


class OpenAICompatProvider:
    def __init__(self, api_key: str, model: str, base_url: str | None = None) -> None:
        self.model = model
        client_kwargs: dict[str, Any] = {"api_key": api_key}
        if base_url:
            client_kwargs["base_url"] = base_url
        self.client = OpenAI(**client_kwargs)

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMResponse:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            tools=tools or None,
        )
        message = response.choices[0].message
        tool_calls: list[ToolCallRequest] = []
        assistant_tool_calls: list[dict[str, Any]] = []
        if message.tool_calls:
            for tool_call in message.tool_calls:
                arguments = tool_call.function.arguments or "{}"
                parsed_arguments = self._safe_load_json(arguments)
                tool_calls.append(
                    ToolCallRequest(
                        id=tool_call.id,
                        name=tool_call.function.name,
                        arguments=parsed_arguments,
                    )
                )
                assistant_tool_calls.append(
                    {
                        "id": tool_call.id,
                        "type": "function",
                        "function": {
                            "name": tool_call.function.name,
                            "arguments": arguments,
                        },
                    }
                )
        assistant_message: dict[str, Any] = {
            "role": "assistant",
            "content": message.content or "",
        }
        if assistant_tool_calls:
            assistant_message["tool_calls"] = assistant_tool_calls
        return LLMResponse(
            content=message.content,
            assistant_message=assistant_message,
            tool_calls=tool_calls,
        )

    @staticmethod
    def _safe_load_json(raw: str) -> dict[str, Any]:
        import json

        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        return data if isinstance(data, dict) else {}
