import unittest
from opencode_adapter import validate_contract_multi_version, agent_available


class TestAdapter(unittest.TestCase):
    def test_validate_contract(self):
        contract = {
            "schemaName": "CommandBatch",
            "schemaVersion": "1.0.0",
            "issuedUtc": "2026-01-13T00:00:00Z",
            "commands": [{"type": "delay", "delayMs": 100}],
        }
        self.assertIsNone(validate_contract_multi_version(contract))

    def test_agent_available(self):
        self.assertTrue(agent_available("copilot"))


if __name__ == "__main__":
    unittest.main()
