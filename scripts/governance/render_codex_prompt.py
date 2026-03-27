#!/usr/bin/env python3
"""Render AAS prompt assets into a ready-to-use Codex prompt."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Optional


REPO_ROOT = Path(__file__).resolve().parents[2]
ALIGNMENT_DIR = REPO_ROOT / ".aas" / "alignment"

BASE_PROMPT = ALIGNMENT_DIR / "PROMPT.md"
PRE_STAGE_OVERRIDE = ALIGNMENT_DIR / "prompt-packs" / "PRE_STAGE_DEFAULT.override.md"
GPT53_TEMPLATE = ALIGNMENT_DIR / "templates" / "GPT53_CODEX_XHIGH_PLAN_PROMPT.md"

OVERRIDE_FILES: dict[str, str] = {
    "aas_root": "AAS_ROOT.override.md",
    "aas_root_wsl_stabilization": "AAS_ROOT_WSL_STABILIZATION.override.md",
    "androidapp": "AndroidApp.override.md",
    "library": "Library.override.md",
    "maelstrom": "Maelstrom.override.md",
    "merlin": "Merlin.override.md",
    "myfortress": "MyFortress.override.md",
    "workbench": "Workbench.override.md",
    "plugin_session": "PLUGIN_SESSION.override.md",
}

TOKEN_MAP: dict[str, str] = {
    "aaroneousautomationsuite": "aas_root",
    "aasroot": "aas_root",
    "androidapp": "androidapp",
    "library": "library",
    "maelstrom": "maelstrom",
    "merlin": "merlin",
    "myfortress": "myfortress",
    "workbench": "workbench",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Render base prompt + optional pre-stage/repo overrides into a single "
            "copy/paste prompt."
        )
    )
    parser.add_argument(
        "--template",
        choices=("session", "gpt53_xhigh"),
        default="session",
        help="Template family to render.",
    )
    parser.add_argument(
        "--task-id",
        default="TASK-ID",
        help="Task identifier value for placeholders.",
    )
    parser.add_argument(
        "--objective",
        default="<objective>",
        help="Objective value for placeholders.",
    )
    parser.add_argument(
        "--repo-path",
        help="Repository path for placeholders and auto override detection. Defaults to cwd.",
    )
    parser.add_argument(
        "--repo-name",
        help="Repository name for placeholders. Defaults to basename(repo-path).",
    )
    parser.add_argument(
        "--repo-key",
        default="auto",
        help=(
            "Prompt-pack override key. Use 'auto' (default), 'none', or one of: "
            + ", ".join(sorted(OVERRIDE_FILES))
        ),
    )
    parser.add_argument(
        "--no-pre-stage",
        action="store_true",
        help="Do not append PRE_STAGE_DEFAULT override (session template only).",
    )
    parser.add_argument(
        "--no-repo-override",
        action="store_true",
        help="Do not append repo-specific override.",
    )
    parser.add_argument(
        "--strict-override",
        action="store_true",
        help="Fail if repo override cannot be resolved when overrides are enabled.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Write rendered prompt to a file. If omitted, print to stdout.",
    )
    parser.add_argument(
        "--list-repo-keys",
        action="store_true",
        help="List valid --repo-key values and exit.",
    )
    return parser.parse_args()


def _normalize_token(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def detect_repo_key(repo_path: Path) -> Optional[str]:
    for part in repo_path.parts:
        if part.lower() == "plugins":
            return "plugin_session"
    normalized = _normalize_token(repo_path.name)
    return TOKEN_MAP.get(normalized)


def resolve_repo_key(raw_key: str, repo_path: Path) -> Optional[str]:
    key = (raw_key or "auto").strip().lower()
    if key == "none":
        return None
    if key == "auto":
        return detect_repo_key(repo_path)
    if key in OVERRIDE_FILES:
        return key
    raise ValueError(f"invalid --repo-key: {raw_key}")


def render_tokens(text: str, repo_name: str, repo_path: Path, task_id: str, objective: str) -> str:
    rendered = text
    replacements = {
        "{{REPO_NAME}}": repo_name,
        "{{REPO_PATH}}": str(repo_path),
        "{{TASK_ID}}": task_id,
        "{{OBJECTIVE}}": objective,
    }
    for token, value in replacements.items():
        rendered = rendered.replace(token, value)
    return rendered


def load_text(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(f"missing prompt asset: {path}")
    return path.read_text(encoding="utf-8", errors="replace").strip()


def build_prompt(
    args: argparse.Namespace, repo_name: str, repo_path: Path
) -> tuple[str, list[str]]:
    notes: list[str] = []
    sections: list[str] = []

    if args.template == "session":
        base = render_tokens(
            load_text(BASE_PROMPT),
            repo_name=repo_name,
            repo_path=repo_path,
            task_id=args.task_id,
            objective=args.objective,
        )
        sections.append(base)
        notes.append("template=session")

        if not args.no_pre_stage:
            sections.append(load_text(PRE_STAGE_OVERRIDE))
            notes.append("pre_stage=enabled")
        else:
            notes.append("pre_stage=disabled")
    else:
        gpt53 = render_tokens(
            load_text(GPT53_TEMPLATE),
            repo_name=repo_name,
            repo_path=repo_path,
            task_id=args.task_id,
            objective=args.objective,
        )
        sections.append(gpt53)
        notes.append("template=gpt53_xhigh")

    if not args.no_repo_override:
        key = resolve_repo_key(args.repo_key, repo_path)
        if key is None:
            notes.append("repo_override=none")
        else:
            override_path = ALIGNMENT_DIR / "prompt-packs" / OVERRIDE_FILES[key]
            if override_path.exists():
                sections.append(load_text(override_path))
                notes.append(f"repo_override={key}")
            elif args.strict_override:
                raise FileNotFoundError(f"missing repo override asset: {override_path}")
            else:
                notes.append(f"repo_override_missing={key}")
    else:
        notes.append("repo_override=disabled")

    rendered = "\n\n".join(section for section in sections if section.strip()).strip() + "\n"
    return rendered, notes


def main() -> int:
    args = parse_args()

    if args.list_repo_keys:
        print("valid_repo_keys:")
        for key in sorted(OVERRIDE_FILES):
            print(f"- {key}")
        return 0

    repo_path = (
        Path(args.repo_path).resolve()
        if args.repo_path
        else Path.cwd().resolve()
    )
    repo_name = (args.repo_name or repo_path.name).strip() or "repository"

    try:
        rendered, notes = build_prompt(args, repo_name=repo_name, repo_path=repo_path)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
        print("codex-prompt-render")
        print(f"- wrote: {args.output}")
        print(f"- repo_name: {repo_name}")
        print(f"- repo_path: {repo_path}")
        for note in notes:
            print(f"- {note}")
        return 0

    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
