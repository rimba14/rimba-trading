import unittest
from unittest.mock import patch, MagicMock, mock_open
import subprocess
import os
import sys

# Mock MetaTrader5 before importing deploy_live
sys.modules["MetaTrader5"] = MagicMock()

import deploy_live

class TestGitHandshake(unittest.TestCase):

    @patch("deploy_live.subprocess.check_output")
    @patch("deploy_live.os.makedirs")
    @patch("builtins.open", new_callable=mock_open)
    def test_initialize_git_handshake_success(self, mock_file, mock_makedirs, mock_check_output):
        # Setup mocks for success: no uncommitted changes, and a valid hash
        mock_check_output.side_effect = [b"", b"abc123hash"]

        with patch("builtins.print") as mock_print:
            deploy_live.initialize_git_handshake()

        # Check calls
        mock_check_output.assert_any_call(['git', 'status', '--porcelain'])
        mock_check_output.assert_any_call(['git', 'rev-parse', 'HEAD'])
        mock_makedirs.assert_called_once_with("C:/Sentinel_Project/data", exist_ok=True)
        mock_file.assert_called_once_with("C:/Sentinel_Project/data/active_git_hash.txt", "w")
        mock_file().write.assert_called_once_with("abc123hash")

        # Verify no warning printed
        warning_calls = [call for call in mock_print.call_args_list if "WARNING" in str(call)]
        self.assertEqual(len(warning_calls), 0)

    @patch("deploy_live.subprocess.check_output")
    @patch("deploy_live.os.makedirs")
    @patch("builtins.open", new_callable=mock_open)
    def test_initialize_git_handshake_uncommitted_changes(self, mock_file, mock_makedirs, mock_check_output):
        # Setup mocks: uncommitted changes exist
        mock_check_output.side_effect = [b"M deploy_live.py", b"abc123hash"]

        with patch("builtins.print") as mock_print:
            deploy_live.initialize_git_handshake()

        # Verify warning was printed
        mock_print.assert_any_call("WARNING: Uncommitted changes detected in repo.")

        # Still should write the hash
        mock_file().write.assert_called_once_with("abc123hash")

    @patch("deploy_live.subprocess.check_output")
    def test_initialize_git_handshake_git_failure(self, mock_check_output):
        # Setup mocks: git command fails
        mock_check_output.side_effect = subprocess.CalledProcessError(1, 'git')

        with patch("builtins.print") as mock_print:
            deploy_live.initialize_git_handshake()

        # Verify warning about failure was printed
        warning_printed = any("Warning: Git handshake or preflight check failed" in str(call) for call in mock_print.call_args_list)
        self.assertTrue(warning_printed)

    @patch("deploy_live.subprocess.check_output")
    @patch("deploy_live.os.makedirs")
    def test_initialize_git_handshake_os_failure(self, mock_makedirs, mock_check_output):
        # Setup mocks: git success but os.makedirs fails
        mock_check_output.side_effect = [b"", b"abc123hash"]
        mock_makedirs.side_effect = OSError("Permission denied")

        with patch("builtins.print") as mock_print:
            deploy_live.initialize_git_handshake()

        # Verify warning about failure was printed
        warning_printed = any("Warning: Git handshake or preflight check failed" in str(call) for call in mock_print.call_args_list)
        self.assertTrue(warning_printed)

if __name__ == "__main__":
    unittest.main()
