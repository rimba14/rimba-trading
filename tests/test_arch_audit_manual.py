import unittest
from unittest.mock import patch, mock_open, MagicMock
import os
import json
from gitagent_arch_audit import ArchSentinel

class TestArchSentinel(unittest.TestCase):
    def setUp(self):
        self.target_dir = "/tmp/sentinel_test"
        self.report_path = "/tmp/sentinel_report.json"
        self.sentinel = ArchSentinel(target_dir=self.target_dir)
        self.sentinel.report_path = self.report_path

    @patch("os.walk")
    @patch("os.path.exists")
    @patch("builtins.open", new_callable=mock_open, read_data="mt5.order_send")
    def test_run_audit_layer_violation(self, mock_file, mock_exists, mock_walk):
        # Mock os.walk to return one python file that is not in allowed_files
        mock_walk.return_value = [
            ("/tmp/sentinel_test", ["subdir"], ["bad_file.py"]),
        ]
        mock_exists.return_value = False # No circular dep files

        report = self.sentinel.run_audit()

        self.assertEqual(report["health_score"], 90)
        self.assertEqual(len(report["violations"]), 1)
        self.assertEqual(report["violations"][0]["type"], "LayerViolation")

        # Verify report was saved
        mock_file.assert_any_call(self.report_path, 'w')

    @patch("os.walk")
    @patch("os.path.exists")
    @patch("builtins.open", new_callable=mock_open, read_data="import vantage_execute")
    def test_run_audit_circular_dep(self, mock_file, mock_exists, mock_walk):
        mock_walk.return_value = []
        mock_exists.return_value = True # Simulate files exist for circular dep check

        report = self.sentinel.run_audit()

        # CircularDep check subtracts 15
        self.assertEqual(report["health_score"], 85)
        self.assertEqual(len(report["violations"]), 1)
        self.assertEqual(report["violations"][0]["type"], "CircularDep")

if __name__ == "__main__":
    unittest.main()
