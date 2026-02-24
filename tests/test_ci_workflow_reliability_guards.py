from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def _assert_branch_scoped_push(path: str) -> None:
    text = _read(path)
    assert "push:" in text
    assert "branches:" in text
    assert "- main" in text
    assert "- master" in text


def test_core_workflows_are_branch_scoped_and_concurrent() -> None:
    files = (
        ".github/workflows/ci.yml",
        ".github/workflows/dashboard-ci.yml",
        ".github/workflows/homegateway-plugin-tests.yml",
        ".github/workflows/opencode_adapter_ci.yml",
        ".github/workflows/snapshot-drift-check.yml",
    )
    for path in files:
        text = _read(path)
        _assert_branch_scoped_push(path)
        assert "concurrency:" in text, path


def test_linear_workflow_has_no_stub_or_invalid_pr_type() -> None:
    text = _read(".github/workflows/linear-integration.yml")
    assert "merged" not in text
    assert "Task board sync would run here" not in text
    assert "searchIssues(term:" in text
    assert "commentCreate(" in text


def test_dashboard_package_has_typecheck_script() -> None:
    text = _read("dashboard/package.json")
    assert '"typecheck"' in text


def test_workflow_lint_exists_for_preemptive_guardrail() -> None:
    text = _read(".github/workflows/workflow-lint.yml")
    assert "rhysd/actionlint@v1" in text


def test_workflow_conditionals_do_not_reference_secrets_context_directly() -> None:
    for workflow in (ROOT / ".github" / "workflows").glob("*.yml"):
        lines = workflow.read_text(encoding="utf-8").splitlines()
        for line_no, line in enumerate(lines, start=1):
            stripped = line.strip()
            if stripped.startswith("if:"):
                assert "secrets." not in stripped, f"{workflow}:{line_no}:{stripped}"
