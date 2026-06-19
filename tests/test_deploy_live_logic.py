import unittest
from unittest.mock import MagicMock, patch, mock_open, call
import sys
import os
import subprocess

# Mock MetaTrader5 before importing deploy_live
mock_mt5 = MagicMock()
sys.modules["MetaTrader5"] = mock_mt5

import deploy_live

class TestDeployLive(unittest.TestCase):

    @patch("deploy_live.subprocess.check_output")
    @patch("deploy_live.os.makedirs")
    @patch("builtins.open", new_callable=mock_open)
    @patch("deploy_live.subprocess.run")
    @patch("deploy_live.mt5")
    @patch("deploy_live.subprocess.Popen")
    @patch("deploy_live.time.sleep")
    @patch("deploy_live.sys.exit")
    def test_main_success_flow(self, mock_exit, mock_sleep, mock_popen, mock_mt5_in_module,
                               mock_run, mock_file_open, mock_makedirs, mock_check_output):

        # Setup mocks
        mock_check_output.return_value = b"test_hash"

        # Mock self-cert success and wmic success
        mock_run.return_value = MagicMock(returncode=0)

        # Mock MT5
        mock_mt5_in_module.initialize.return_value = True
        mock_acc_info = MagicMock()
        mock_acc_info.company = "Test Broker"
        mock_acc_info.server = "Test Server"
        mock_acc_info.login = 12345
        mock_mt5_in_module.account_info.return_value = mock_acc_info

        # Mock subprocess.Popen
        mock_popen.return_value = MagicMock(pid=999)

        # We need to break the infinite loop in main
        mock_sleep.side_effect = [None, KeyboardInterrupt]

        # Run main
        deploy_live.main()

        # Verify Phase 1 (Git handshake)
        mock_check_output.assert_called_with(["git", "rev-parse", "HEAD"])
        mock_file_open.assert_called_with("C:/Sentinel_Project/data/active_git_hash.txt", "w")
        mock_file_open().write.assert_called_with("test_hash")

        # Verify Phase 1 (Purge - now uses subprocess.run)
        daemons = ["sentinel_slow_loop", "chat_gemma", "hermes_orchestrator", "profit_manager", "fastapi_sniper", "risk_agent"]
        expected_calls = [
            call(["wmic", "process", "where", f"commandline like '%{d}%'", "delete"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for d in daemons
        ]
        mock_run.assert_has_calls(expected_calls, any_order=True)

        # Verify Phase 2 (Self-cert)
        self.assertTrue(any("self_cert.py" in str(c) for c in mock_run.call_args_list))

        # Verify Phase 3 (MT5)
        mock_mt5_in_module.initialize.assert_called_once()
        mock_mt5_in_module.account_info.assert_called_once()
        mock_mt5_in_module.shutdown.assert_called_once()

        # Verify Phase 4 (Ignition)
        self.assertEqual(mock_popen.call_count, 4)

        # Verify termination on KeyboardInterrupt
        for name, p in [("fastapi_sniper", mock_popen()), ("risk_agent", mock_popen()), ("profit_manager", mock_popen()), ("sentinel_slow_loop", mock_popen())]:
             p.terminate.assert_called()

if __name__ == "__main__":
    unittest.main()
