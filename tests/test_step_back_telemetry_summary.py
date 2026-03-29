from __future__ import annotations

import unittest

from core.step_back_telemetry import summarize_step_back_telemetry


class StepBackTelemetrySummaryTests(unittest.TestCase):
    def test_summarize_step_back_telemetry_aggregates_outcomes(self) -> None:
        traces = [
            {
                "history": [
                    {"outcome": "soft_block"},
                    {"outcome": "soft_block"},
                ],
                "result": {"outcome": "complete"},
            },
            {
                "history": [],
                "result": {
                    "outcome": "hard_block",
                    "hardBlockQualification": {
                        "retriesExhausted": True,
                        "alternativePathAttempted": False,
                        "externalUnblockRequired": True,
                        "unblockInputsProvided": True,
                    },
                },
            },
            {
                "history": [{"outcome": "soft_block"}],
                "result": {"outcome": "in_progress"},
            },
        ]

        summary = summarize_step_back_telemetry(traces)

        self.assertEqual(summary["tracesScanned"], 3)
        self.assertEqual(summary["softBlockCyclesTotal"], 3)
        self.assertEqual(summary["tracesWithSoftBlock"], 2)
        self.assertEqual(summary["recoveredAfterSoftBlock"], 1)
        self.assertEqual(summary["hardBlockTotal"], 1)
        self.assertEqual(summary["completeTotal"], 1)
        self.assertEqual(summary["inProgressTotal"], 1)
        self.assertEqual(summary["falseHardBlockSignals"], 1)
        self.assertAlmostEqual(summary["recoverySuccessRate"], 0.5)
        self.assertAlmostEqual(summary["avgSoftBlockCycles"], 1.5)
