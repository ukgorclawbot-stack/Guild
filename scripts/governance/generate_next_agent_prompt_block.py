#!/usr/bin/env python3
"""Generate or apply NEXT_AGENT_PROMPT blocks for handoff artifacts."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

BEGIN_MARKER = "NEXT_AGENT_PROMPT_BEGIN"
END_MARKER = "NEXT_AGENT_PROMPT_END"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a standardized next-agent prompt block"
    )
    parser.add_argument("--task-id", required=True, help="Task identifier")
    parser.add_argument("--objective", required=True, help="Primary objective")
    parser.add_argument(
        "--status",
        required=True,
        choices=("in_progress", "complete", "hard_block"),
        help="Current status",
    )
    parser.add_argument("--primary-repo", required=True, help="Primary repository name")
    parser.add_argument(
        "--allowed-write-scope",
        action="append",
        default=[],
        help="Allowed write scope entry (repeatable)",
    )
    parser.add_argument(
        "--first-action",
        action="append",
        default=[],
        help="First action item (repeatable)",
    )
    parser.add_argument(
        "--verify-command",
        action="append",
        default=[],
        help="Required verification command (repeatable)",
    )
    parser.add_argument(
        "--artifact",
        action="append",
        default=[],
        help="Key context artifact path (repeatable)",
    )
    parser.add_argument(
        "--risk",
        action="append",
        default=[],
        help="Open risk/blocker item (repeatable)",
    )
    parser.add_argument(
        "--done-criterion",
        action="append",
        default=[],
        help="Definition-of-done criterion (repeatable)",
    )
    parser.add_argument(
        "--hard-block-reason",
        default="",
        help="Hard-block reason (required when status=hard_block)",
    )
    parser.add_argument(
        "--hard-block-unblock",
        action="append",
        default=[],
        help="Required external unblock input/action (repeatable for hard_block)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Write generated block to this file (plain text block)",
    )
    parser.add_argument(
        "--apply-to",
        type=Path,
        help=(
            "Apply block to markdown file by replacing existing markers if present, "
            "or appending a '## Next Agent Prompt Output' section."
        ),
    )
    return parser.parse_args()


def numbered_lines(items: list[str], placeholders: list[str]) -> list[str]:
    source = items if items else placeholders
    return [f"{idx}. {text}" for idx, text in enumerate(source, start=1)]


def bullet_lines(items: list[str], placeholders: list[str]) -> list[str]:
    source = items if items else placeholders
    return [f"- {text}" for text in source]


def build_block(args: argparse.Namespace) -> str:
    if args.status == "hard_block":
        if not args.hard_block_reason.strip():
            raise ValueError("--hard-block-reason is required when --status=hard_block")
        if len(args.hard_block_unblock) == 0:
            raise ValueError(
                "at least one --hard-block-unblock is required when --status=hard_block"
            )

    allowed_scope = ", ".join(args.allowed_write_scope) if args.allowed_write_scope else "<comma-separated paths/repos>"

    lines: list[str] = [
        BEGIN_MARKER,
        f"Task ID: {args.task_id}",
        f"Primary objective: {args.objective}",
        f"Current status: {args.status}",
        f"Primary repo: {args.primary_repo}",
        f"Allowed write scope: {allowed_scope}",
        "",
        "Execution directive:",
        "- Continue from current state using micro-batches.",
        "- Follow startup handshake and scoped/indexed search policy.",
        "- Preserve session memory continuity.",
        "",
        "First actions:",
    ]
    lines.extend(numbered_lines(args.first_action, ["<first command/action>", "<second command/action>", "<third command/action>"]))
    lines.extend(
        [
            "",
            "Required verification:",
        ]
    )
    lines.extend(bullet_lines(args.verify_command, ["<command 1>", "<command 2>"]))
    lines.extend(
        [
            "",
            "Key context artifacts:",
        ]
    )
    lines.extend(
        bullet_lines(
            args.artifact,
            [
                "Session memory: .aas/alignment/SESSION_MEMORY_<TASK_ID>.md",
                "Plan/work packet: <path>",
                "Diagnostics: <path(s)>",
            ],
        )
    )
    lines.extend(
        [
            "",
            "Open risks/blockers:",
        ]
    )
    lines.extend(bullet_lines(args.risk, ["<risk 1>", "<risk 2>"]))

    if args.status == "hard_block":
        lines.extend(
            [
                "",
                "If status=hard_block:",
                f"- Hard-block reason: {args.hard_block_reason}",
                "- Required external unblock inputs/actions: "
                + "; ".join(args.hard_block_unblock),
            ]
        )

    lines.extend(
        [
            "",
            "Definition of done from here:",
        ]
    )
    lines.extend(bullet_lines(args.done_criterion, ["<done criterion 1>", "<done criterion 2>"]))
    lines.append(END_MARKER)
    return "\n".join(lines) + "\n"


def apply_to_markdown(path: Path, block: str) -> None:
    if not path.exists():
        raise FileNotFoundError(f"apply target missing: {path}")

    text = path.read_text(encoding="utf-8", errors="replace")
    marker_pattern = re.compile(
        re.escape(BEGIN_MARKER) + r".*?" + re.escape(END_MARKER),
        re.DOTALL,
    )

    if marker_pattern.search(text):
        new_text = marker_pattern.sub(block.strip(), text, count=1)
    else:
        addition = (
            "\n\n## Next Agent Prompt Output\n"
            "```text\n"
            + block
            + "```\n"
        )
        new_text = text.rstrip() + addition
    path.write_text(new_text, encoding="utf-8")


def main() -> int:
    args = parse_args()
    try:
        block = build_block(args)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(block, encoding="utf-8")

    if args.apply_to is not None:
        apply_to_markdown(args.apply_to, block)

    if args.output is None and args.apply_to is None:
        print(block, end="")
    else:
        print("next-agent-prompt-generate")
        if args.output is not None:
            print(f"- wrote block: {args.output}")
        if args.apply_to is not None:
            print(f"- applied to: {args.apply_to}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

