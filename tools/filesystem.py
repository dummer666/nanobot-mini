from __future__ import annotations

from pathlib import Path
from typing import Any


class WorkspaceGuard:
    def __init__(self, workspace: Path) -> None:
        self.workspace = workspace.resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)

    def resolve_path(self, raw_path: str) -> Path:
        candidate = (self.workspace / raw_path).resolve()
        try:
            candidate.relative_to(self.workspace)
        except ValueError as exc:
            raise ValueError("Path is outside the workspace") from exc
        return candidate


def list_dir(workspace_guard: WorkspaceGuard, path: str = ".") -> str:
    target = workspace_guard.resolve_path(path)
    if not target.exists():
        return f"Error: path does not exist: {path}"
    if not target.is_dir():
        return f"Error: path is not a directory: {path}"
    items = []
    for child in sorted(target.iterdir(), key=lambda item: item.name.lower()):
        suffix = "/" if child.is_dir() else ""
        items.append(f"{child.name}{suffix}")
    return "\n".join(items) if items else "(empty directory)"


def read_file(workspace_guard: WorkspaceGuard, path: str) -> str:
    target = workspace_guard.resolve_path(path)
    if not target.exists():
        return f"Error: file does not exist: {path}"
    if not target.is_file():
        return f"Error: path is not a file: {path}"
    return target.read_text(encoding="utf-8")


def write_file(workspace_guard: WorkspaceGuard, path: str, content: str) -> str:
    target = workspace_guard.resolve_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"Wrote {len(content)} characters to {path}"


def build_filesystem_tools(workspace_guard: WorkspaceGuard) -> dict[str, Any]:
    return {
        "list_dir": lambda path=".": list_dir(workspace_guard, path),
        "read_file": lambda path: read_file(workspace_guard, path),
        "write_file": lambda path, content: write_file(workspace_guard, path, content),
    }
