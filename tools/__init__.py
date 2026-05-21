from __future__ import annotations

from typing import Any, Callable


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, Callable[..., str]] = {}
        self._schemas: dict[str, dict[str, Any]] = {}

    def register(self, name: str, schema: dict[str, Any], func: Callable[..., str]) -> None:
        self._tools[name] = func
        self._schemas[name] = schema

    @property
    def tool_schemas(self) -> list[dict[str, Any]]:
        payload = []
        for name, schema in self._schemas.items():
            payload.append(
                {
                    "type": "function",
                    "function": {
                        "name": name,
                        **schema,
                    },
                }
            )
        return payload

    def execute(self, name: str, arguments: dict[str, Any]) -> str:
        if name not in self._tools:
            return f"Error: tool not found: {name}"
        try:
            return self._tools[name](**arguments)
        except TypeError as exc:
            return f"Error: invalid arguments for {name}: {exc}"
        except Exception as exc:
            return f"Error: tool {name} failed: {exc}"


def register_default_tools(registry: ToolRegistry, filesystem_tools: dict[str, Any]) -> None:
    registry.register(
        "list_dir",
        {
            "description": "List files and folders inside a workspace directory.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative directory path."}
                },
                "required": [],
                "additionalProperties": False,
            },
        },
        filesystem_tools["list_dir"],
    )
    registry.register(
        "read_file",
        {
            "description": "Read a text file from the workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative file path."}
                },
                "required": ["path"],
                "additionalProperties": False,
            },
        },
        filesystem_tools["read_file"],
    )
    registry.register(
        "write_file",
        {
            "description": "Write text content to a file inside the workspace.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative file path."},
                    "content": {"type": "string", "description": "Full file content."}
                },
                "required": ["path", "content"],
                "additionalProperties": False,
            },
        },
        filesystem_tools["write_file"],
    )
