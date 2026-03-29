from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from core.orchestration_validation import ValidationResults, run_validation


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


class OrchestrationValidationTests(unittest.TestCase):
    def test_run_validation_is_importable_from_core_module(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            records_root = tmp_path / "records"
            _write_json(
                records_root / "decision" / "decision.json",
                {"decision_id": "decision-1"},
            )
            _write_json(
                records_root / "work-packet" / "work-packet.json",
                {"work_packet_id": "wp-1"},
            )
            _write_json(
                records_root / "outcome" / "outcome.json",
                {"outcome_id": "outcome-1", "work_packet_id": "wp-1"},
            )

            results = run_validation(
                repo_root=tmp_path,
                records_root=records_root,
                skip_schema=True,
                verbose=False,
            )

            self.assertIsInstance(results, ValidationResults)
            self.assertTrue(results.is_valid())
            self.assertEqual(results.known_work_packet_ids, {"wp-1"})
