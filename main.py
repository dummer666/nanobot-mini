from __future__ import annotations

import argparse
import re
from pathlib import Path

from agent import AgentConfig, MiniAgent, load_config


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="nanobot-mini v1.0")
    parser.add_argument(
        "--config",
        default="config.json",
        help="Path to config.json (default: ./config.json)",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run a single prompt")
    run_parser.add_argument("prompt", help="Prompt text to send")

    subparsers.add_parser("chat", help="Start an interactive chat session")
    subparsers.add_parser(
        "reset-context",
        help="Clear saved session and trace files after confirmation",
    )
    return parser


def run_single(agent: MiniAgent, prompt: str) -> int:
    reply = agent.run_once(prompt)
    print(format_terminal_output(reply))
    return 0


def run_chat(agent: MiniAgent) -> int:
    print("nanobot-mini chat")
    print("Type 'exit' or 'quit' to leave.")
    while True:
        try:
            prompt = input("\nYou> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not prompt:
            continue
        if prompt.lower() in {"exit", "quit"}:
            return 0
        reply = agent.run_once(prompt)
        print(f"\nAgent> {format_terminal_output(reply)}")


def format_terminal_output(text: str) -> str:
    text = text.replace("\r\n", "\n")
    text = re.sub(r"```[a-zA-Z0-9_+-]*\n", "", text)
    text = text.replace("```", "")
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"__(.*?)__", r"\1", text)

    formatted_lines: list[str] = []
    for raw_line in text.split("\n"):
        line = raw_line.rstrip()
        line = re.sub(r"^#{1,6}\s*", "", line)

        if re.fullmatch(r"\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?", line):
            continue

        if line.strip().startswith("|") and line.strip().endswith("|"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            line = " | ".join(cell for cell in cells if cell)

        formatted_lines.append(line)

    return "\n".join(formatted_lines).strip()


def reset_context(config: AgentConfig) -> int:
    targets = [config.session_file]
    if config.trace_file:
        targets.append(config.trace_file)

    print("This will delete saved context files:")
    for target in targets:
        print(f"- {target}")
    print("Workspace files will not be touched.")

    try:
        confirmation = input("Type RESET to continue: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        print("Cancelled.")
        return 1

    if confirmation != "RESET":
        print("Cancelled.")
        return 1

    removed = 0
    for target in targets:
        if target.exists():
            target.unlink()
            removed += 1

    print(f"Reset complete. Removed {removed} file(s).")
    return 0


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    config_path = Path(args.config).resolve()
    config = load_config(config_path)
    if args.command == "reset-context":
        return reset_context(config)

    agent = MiniAgent(config)
    if args.command == "run":
        return run_single(agent, args.prompt)
    return run_chat(agent)


if __name__ == "__main__":
    raise SystemExit(main())