from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts/governance/build_dependency_master_list.py"


def _run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        text=True,
        capture_output=True,
        check=False,
    )


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _seed_repo(root: Path) -> None:
    _write(
        root / "requirements.txt",
        "\n".join(
            [
                "requests>=2.31.0",
                "aiohttp==3.13.3",
                "openai>=1.0.0",
            ]
        )
        + "\n",
    )
    _write(
        root / "constraints.txt",
        "\n".join(
            [
                "requests==2.32.5",
                "aiohttp==3.13.3",
            ]
        )
        + "\n",
    )
    _write(
        root / "pyproject.toml",
        "\n".join(
            [
                "[project]",
                "name = 'sample-aas'",
                "version = '0.1.0'",
                "dependencies = [",
                "  'langchain-core>=1.0.0',",
                "  'pydantic>=2.0.0'",
                "]",
            ]
        )
        + "\n",
    )
    _write(
        root / "dashboard/package.json",
        json.dumps(
            {
                "name": "dashboard",
                "version": "0.0.0",
                "dependencies": {
                    "axios": "1.6.8",
                    "react": "^18.2.0",
                },
                "devDependencies": {
                    "typescript": "~5.5.0",
                },
            },
            indent=2,
        )
        + "\n",
    )
    _write(
        root / "Dockerfile",
        "\n".join(
            [
                "FROM --platform=$BUILDPLATFORM python:3.12-slim AS base",
                "FROM redis:7.2",
            ]
        )
        + "\n",
    )
    _write(
        root / "docker-compose.yml",
        "\n".join(
            [
                "services:",
                "  cache:",
                "    image: redis:7.2",
            ]
        )
        + "\n",
    )
    _write(
        root / ".github/workflows/ci.yml",
        "\n".join(
            [
                "name: ci",
                "on: [push]",
                "jobs:",
                "  tests:",
                "    runs-on: ubuntu-latest",
                "    steps:",
                "      - uses: actions/checkout@v4",
                "      - uses: org/action@9f9c5b4cb9db696ef6d5c54827f78ec0f7f2f65a",
                "      - uses: docker://alpine:3.20",
            ]
        )
        + "\n",
    )
    _write(
        root / ".gitmodules",
        "\n".join(
            [
                '[submodule "Library"]',
                "  path = Library",
                "  url = https://github.com/Aarogaming/Library.git",
            ]
        )
        + "\n",
    )


def test_dependency_master_list_build_is_stable(tmp_path: Path) -> None:
    _seed_repo(tmp_path)
    json_out = tmp_path / "artifacts/diagnostics/dependency_master_list.json"
    md_out = tmp_path / "docs/planning/DEPENDENCY_MASTER_LIST_LATEST.md"

    args = [
        "--repo-root",
        str(tmp_path),
        "--json-out",
        str(json_out),
        "--markdown-out",
        str(md_out),
    ]
    first = _run(args)
    assert first.returncode == 0, first.stdout + first.stderr
    second = _run(args)
    assert second.returncode == 0, second.stdout + second.stderr
    assert "changed: false" in second.stdout

    payload = json.loads(json_out.read_text(encoding="utf-8"))
    by_id = {row["dependency_id"]: row for row in payload["dependencies"]}

    assert "python:requests" in by_id
    assert "python:aiohttp" in by_id
    assert "python:langchain-core" in by_id
    assert "npm:axios" in by_id
    assert "docker-image:python" in by_id
    assert "github-action:actions/checkout" in by_id
    assert "git-submodule:library" in by_id
    assert by_id["python:aiohttp"]["pinned_references"] >= 1
    assert by_id["python:requests"]["nativeization_strategy"] == "candidate_high"

    opportunities = {
        entry["id"] for entry in payload.get("reduction_opportunities", [])
    }
    assert "transport-client-consolidation" in opportunities

    markdown = md_out.read_text(encoding="utf-8")
    assert "AAS Dependency Master List (Latest)" in markdown
    assert "reduction_opportunities" not in markdown
    assert "build_dependency_master_list.py" in markdown


def test_dependency_master_list_rejects_library_output_paths(tmp_path: Path) -> None:
    _seed_repo(tmp_path)
    proc = _run(
        [
            "--repo-root",
            str(tmp_path),
            "--json-out",
            "Library/catalog/dependency_master_list.json",
            "--no-markdown",
        ]
    )
    assert proc.returncode == 2
    assert "direct_write_to_library_forbidden:json_out" in proc.stdout
