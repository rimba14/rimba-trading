import unittest
from unittest.mock import MagicMock, patch
import sys
import os

# Mock MetaTrader5 before importing deploy_live to avoid ImportError on Linux
mock_mt5 = MagicMock()
sys.modules["MetaTrader5"] = mock_mt5

import deploy_live

class TestRunSelfCertification(unittest.TestCase):

    @patch("deploy_live.subprocess.run")
    @patch("deploy_live.sys.exit")
    def test_run_self_certification_success(self, mock_exit, mock_run):
        # Setup: Mock successful subprocess run
        mock_run.return_value = MagicMock(returncode=0)

        # Action: Run the function
        deploy_live.run_self_certification()

        # Verification: Assert subprocess.run was called with correct arguments
        mock_run.assert_called_once()
        args, kwargs = mock_run.call_args

        # Check command list
        cmd = args[0]
        self.assertEqual(cmd[0], sys.executable)
        self.assertEqual(cmd[1], "self_cert.py")

        # Check kwargs
        self.assertTrue(kwargs.get("capture_output"))
        self.assertTrue(kwargs.get("text"))
        self.assertEqual(kwargs.get("encoding"), "utf-8")

        # Assert sys.exit was NOT called
        mock_exit.assert_not_called()

    @patch("deploy_live.subprocess.run")
    @patch("deploy_live.sys.exit")
    def test_run_self_certification_failure(self, mock_exit, mock_run):
        # Setup: Mock failed subprocess run
        mock_run.return_value = MagicMock(returncode=1, stdout="Error info", stderr="Error log")

        # Action: Run the function
        deploy_live.run_self_certification()

        # Verification: Assert sys.exit(1) was called
        mock_exit.assert_called_once_with(1)
        mock_run.assert_called_once()

if __name__ == "__main__":
    unittest.main()
