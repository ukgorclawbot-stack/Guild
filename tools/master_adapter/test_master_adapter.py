import unittest
import sys
import os

sys.path.append(os.path.dirname(__file__))
from master_adapter import validate_contract  # noqa: E402


class TestMasterAdapter(unittest.TestCase):
    def test_validate_contract(self):
        contract = {
            "schemaName": "CommandBatch",
            "schemaVersion": "1.0.0",
            "issuedUtc": "2026-01-13T00:00:00Z",
            "commands": [{"type": "delay", "delayMs": 100}],
        }
        self.assertIsNone(validate_contract(contract))


if __name__ == "__main__":
    unittest.main()
