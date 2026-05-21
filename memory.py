from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class SessionStore:
    def __init__(self, session_file: Path, keep_last: int = 30) -> None:
        self.session_file = session_file
        self.keep_last = keep_last

    def load_messages(self) -> list[dict[str, Any]]:
        if not self.session_file.exists():
            return []
        try:
            data = json.loads(self.session_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []
        if not isinstance(data, list):
            return []
        return [item for item in data if isinstance(item, dict)]

    def save_messages(self, messages: list[dict[str, Any]]) -> None:
        self.session_file.parent.mkdir(parents=True, exist_ok=True)
        trimmed = messages[-self.keep_last :]
        self.session_file.write_text(
            json.dumps(trimmed, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


class TraceStore:
    def __init__(self, trace_file: Path, keep_last: int = 50) -> None:
        self.trace_file = trace_file
        self.keep_last = keep_last

    def load_traces(self) -> list[dict[str, Any]]:
        if not self.trace_file.exists():
            return []
        try:
            data = json.loads(self.trace_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []
        if not isinstance(data, list):
            return []
        return [item for item in data if isinstance(item, dict)]

    def append_trace(self, trace: dict[str, Any]) -> None:
        self.trace_file.parent.mkdir(parents=True, exist_ok=True)
        traces = self.load_traces()
        traces.append(trace)
        trimmed = traces[-self.keep_last :]
        self.trace_file.write_text(
            json.dumps(trimmed, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
