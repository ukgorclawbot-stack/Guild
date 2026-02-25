from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path


def _load_module():
    root = Path(__file__).resolve().parents[1]
    path = root / "scripts" / "governance" / "validate_pointer_integrity.py"
    spec = importlib.util.spec_from_file_location("validate_pointer_integrity", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    original = sys.modules.get("validate_pointer_integrity")
    sys.modules["validate_pointer_integrity"] = module
    try:
        spec.loader.exec_module(module)  # type: ignore[assignment]
    finally:
        if original is None:
            sys.modules.pop("validate_pointer_integrity", None)
        else:
            sys.modules["validate_pointer_integrity"] = original
    return module


def test_extract_upstream_path() -> None:
    module = _load_module()
    text1 = "Upstream source of truth: `Library/docs/source-of-truth/FEDERATION_CONTRACT_V1.md`"
    assert (
        module._extract_upstream_path(text1)
        == "Library/docs/source-of-truth/FEDERATION_CONTRACT_V1.md"
    )

    text2 = "Upstream source of truth: Library/docs/source-of-truth/FEDERATION_CONTRACT_V1.md"
    assert (
        module._extract_upstream_path(text2)
        == "Library/docs/source-of-truth/FEDERATION_CONTRACT_V1.md"
    )

    text3 = "Some other text without prefix"
    assert module._extract_upstream_path(text3) is None


def test_evaluate_missing_doc(tmp_path: Path) -> None:
    module = _load_module()
    result = module.evaluate(tmp_path, pointer_docs=["missing.md"], pointer_json=[])
    assert result["ok"] is False
    assert any("missing.md:missing" in err for err in result["errors"])


def test_evaluate_invalid_doc_no_upstream(tmp_path: Path) -> None:
    module = _load_module()
    doc_path = tmp_path / "doc.md"
    doc_path.write_text("Hello World\nNo upstream here.", encoding="utf-8")
    result = module.evaluate(tmp_path, pointer_docs=["doc.md"], pointer_json=[])
    assert result["ok"] is False
    assert any(
        "doc.md:missing_upstream_source_of_truth" in err for err in result["errors"]
    )


def test_evaluate_valid_doc(tmp_path: Path) -> None:
    module = _load_module()
    doc_path = tmp_path / "doc.md"
    upstream_path = tmp_path / "Library" / "docs" / "source-of-truth" / "UPSTREAM.md"
    upstream_path.parent.mkdir(parents=True, exist_ok=True)
    upstream_path.write_text("Upstream content", encoding="utf-8")

    doc_path.write_text(
        "Pointer Contract\nUpstream source of truth: `Library/docs/source-of-truth/UPSTREAM.md`",
        encoding="utf-8",
    )

    result = module.evaluate(tmp_path, pointer_docs=["doc.md"], pointer_json=[])
    assert result["ok"] is True
    assert result["errors"] == []
    assert result["warnings"] == []


def test_evaluate_missing_json(tmp_path: Path) -> None:
    module = _load_module()
    result = module.evaluate(tmp_path, pointer_docs=[], pointer_json=["missing.json"])
    assert result["ok"] is False
    assert any("missing.json:missing" in err for err in result["errors"])


def test_evaluate_invalid_json(tmp_path: Path) -> None:
    module = _load_module()
    json_path = tmp_path / "config.json"
    json_path.write_text("{not-json", encoding="utf-8")
    result = module.evaluate(tmp_path, pointer_docs=[], pointer_json=["config.json"])
    assert result["ok"] is False
    assert any("config.json:invalid_json" in err for err in result["errors"])


def test_evaluate_valid_json(tmp_path: Path) -> None:
    module = _load_module()
    json_path = tmp_path / "config.json"
    upstream_path = tmp_path / "Library" / "docs" / "source-of-truth" / "config.json"
    upstream_path.parent.mkdir(parents=True, exist_ok=True)
    upstream_path.write_text("{}", encoding="utf-8")

    json_path.write_text(
        json.dumps({"source_of_truth": "Library/docs/source-of-truth/config.json"}),
        encoding="utf-8",
    )

    result = module.evaluate(tmp_path, pointer_docs=[], pointer_json=["config.json"])
    assert result["ok"] is True
    assert result["errors"] == []
    assert result["warnings"] == []
