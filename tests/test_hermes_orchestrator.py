import unittest
import os
import json
import shutil
import tempfile
from unittest.mock import patch, MagicMock
import sys

# Mock MetaTrader5 before importing hermes_orchestrator
mock_mt5 = MagicMock()
sys.modules['MetaTrader5'] = mock_mt5

import hermes_orchestrator

class TestHermesOrchestrator(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.diagnostics_dir = os.path.join(self.test_dir, "pending_diagnostics")
        self.delegated_dir = os.path.join(self.test_dir, "delegated_sandbox")
        os.makedirs(self.diagnostics_dir)
        os.makedirs(self.delegated_dir)

        # Patch the directories in hermes_orchestrator
        self.patcher1 = patch('hermes_orchestrator.DIAGNOSTICS_DIR', self.diagnostics_dir)
        self.patcher2 = patch('hermes_orchestrator.DELEGATED_TASKS_DIR', self.delegated_dir)
        self.patcher1.start()
        self.patcher2.start()

    def tearDown(self):
        self.patcher1.stop()
        self.patcher2.stop()
        shutil.rmtree(self.test_dir)

    def test_execute_leap_loop_success(self):
        task_id = "sandbox_task_123_test.json"
        task_path = os.path.join(self.delegated_dir, task_id)
        task_data = {
            "status": "AWAITING_SUBAGENT_EXECUTION",
            "anomaly_description": "Test Anomaly",
            "leap_constraints": {
                "max_self_correction_iterations": 3
            }
        }
        with open(task_path, 'w') as f:
            json.dump(task_data, f)

        # Mock subprocess.run to succeed on the second attempt
        with patch('subprocess.run') as mock_run:
            # First call (iteration 1) returns non-zero, second call (iteration 2) returns zero
            mock_run.side_effect = [
                MagicMock(returncode=1, stderr="Syntax Error"),
                MagicMock(returncode=0)
            ]

            with patch('time.sleep'): # Speed up tests
                hermes_orchestrator.execute_leap_loop()

        with open(task_path, 'r') as f:
            updated_data = json.load(f)

        self.assertEqual(updated_data["status"], "RESOLVED")
        self.assertTrue(os.path.exists(os.path.join(self.delegated_dir, f"candidate_patch_{task_id}.py")))

    def test_execute_leap_loop_failure(self):
        task_id = "sandbox_task_456_fail.json"
        task_path = os.path.join(self.delegated_dir, task_id)
        task_data = {
            "status": "AWAITING_SUBAGENT_EXECUTION",
            "anomaly_description": "Fail Anomaly",
            "leap_constraints": {
                "max_self_correction_iterations": 2
            }
        }
        with open(task_path, 'w') as f:
            json.dump(task_data, f)

        # Mock subprocess.run to always fail
        with patch('subprocess.run') as mock_run:
            mock_run.return_value = MagicMock(returncode=1, stderr="Persistent Error")

            with patch('time.sleep'):
                hermes_orchestrator.execute_leap_loop()

        with open(task_path, 'r') as f:
            updated_data = json.load(f)

        self.assertEqual(updated_data["status"], "FAILED_CIRCUIT_BREAKER_TRIGGERED")

if __name__ == '__main__':
    unittest.main()
