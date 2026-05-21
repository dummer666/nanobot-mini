from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import json
from uuid import uuid4
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from memory import SessionStore, TraceStore
from provider import OpenAICompatProvider
from tools import ToolRegistry, register_default_tools
from tools.filesystem import WorkspaceGuard, build_filesystem_tools


@dataclass
class AgentConfig:
    api_key: str
    model: str
    workspace: Path
    session_file: Path
    max_iterations: int
    base_url: str | None = None
    trace_file: Path | None = None


class MiniAgent:
    def __init__(self, config: AgentConfig) -> None:
        self.config = config
        self.provider = OpenAICompatProvider(
            api_key=config.api_key,
            model=config.model,
            base_url=config.base_url,
        )
        self.store = SessionStore(config.session_file)
        self.trace_store = TraceStore(config.trace_file) if config.trace_file else None
        self.registry = ToolRegistry()
        workspace_guard = WorkspaceGuard(config.workspace)
        register_default_tools(self.registry, build_filesystem_tools(workspace_guard))

    def run_once(self, user_message: str, *, persist: bool = True) -> str:
        messages = self.store.load_messages()
        messages.append({"role": "user", "content": user_message})
        trace = self._create_trace(user_message, messages, persist)
        try:
            final_text = self._run_loop(messages, trace)
        except Exception as exc:
            trace["status"] = "error"
            trace["error"] = str(exc)
            trace["finished_at"] = self._timestamp()
            trace["messages_after_run"] = deepcopy(messages)
            self._save_trace(trace)
            raise

        if persist:
            self.store.save_messages(messages)
        trace["status"] = "completed"
        trace["final_text"] = final_text
        trace["finished_at"] = self._timestamp()
        trace["messages_after_run"] = deepcopy(messages)
        self._save_trace(trace)
        return final_text

    def _run_loop(self, messages: list[dict[str, Any]], trace: dict[str, Any]) -> str:
        for _iteration in range(self.config.max_iterations):
            iteration_trace: dict[str, Any] = {
                "iteration": _iteration + 1,
                "request": {
                    "messages": deepcopy(messages),
                    "tools": deepcopy(self.registry.tool_schemas),
                },
                "tool_results": [],
            }
            response = self.provider.chat(messages, self.registry.tool_schemas)
            iteration_trace["response"] = {
                "content": response.content,
                "assistant_message": deepcopy(response.assistant_message),
                "tool_calls": [
                    {
                        "id": tool_call.id,
                        "name": tool_call.name,
                        "arguments": deepcopy(tool_call.arguments),
                    }
                    for tool_call in response.tool_calls
                ],
            }
            messages.append(response.assistant_message)
            if not response.tool_calls:
                trace["iterations"].append(iteration_trace)
                return (response.content or "").strip() or "[Empty response]"

            for tool_call in response.tool_calls:
                result = self.registry.execute(tool_call.name, tool_call.arguments)
                iteration_trace["tool_results"].append(
                    {
                        "tool_call_id": tool_call.id,
                        "name": tool_call.name,
                        "arguments": deepcopy(tool_call.arguments),
                        "result": result,
                    }
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": result,
                    }
                )
            trace["iterations"].append(iteration_trace)
        trace["status"] = "max_iterations_exceeded"
        return f"Error: exceeded max_iterations={self.config.max_iterations}"

    def _create_trace(
        self,
        user_message: str,
        messages: list[dict[str, Any]],
        persist: bool,
    ) -> dict[str, Any]:
        return {
            "run_id": str(uuid4()),
            "started_at": self._timestamp(),
            "user_message": user_message,
            "model": self.config.model,
            "base_url": self.config.base_url,
            "persist": persist,
            "initial_messages": deepcopy(messages),
            "iterations": [],
        }

    def _save_trace(self, trace: dict[str, Any]) -> None:
        if self.trace_store:
            self.trace_store.append_trace(trace)

    @staticmethod
    def _timestamp() -> str:
        return datetime.now(timezone.utc).isoformat()


def load_config(config_path: Path) -> AgentConfig:
    raw = json.loads(config_path.read_text(encoding="utf-8"))
    workspace = (config_path.parent / raw.get("workspace", "./workspace")).resolve()
    session_file = (config_path.parent / raw.get("session_file", "./session.json")).resolve()
    trace_path_raw = raw.get("trace_file")
    trace_file = None
    if trace_path_raw:
        trace_file = (config_path.parent / str(trace_path_raw)).resolve()
    api_key = str(raw.get("api_key") or "").strip()
    if not api_key:
        raise ValueError("config.json is missing api_key")
    model = str(raw.get("model") or "").strip()
    if not model:
        raise ValueError("config.json is missing model")
    base_url = str(raw.get("base_url") or "").strip() or None
    max_iterations = int(raw.get("max_iterations", 6))
    return AgentConfig(
        api_key=api_key,
        model=model,
        base_url=base_url,
        workspace=workspace,
        session_file=session_file,
        max_iterations=max_iterations,
        trace_file=trace_file,
    )
