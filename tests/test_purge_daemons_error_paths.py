import unittest
from unittest.mock import patch, MagicMock
import subprocess
import sys

# Mock MetaTrader5 to avoid import errors
sys.modules["MetaTrader5"] = MagicMock()

import deploy_live

class TestPurgeDaemonsErrorPaths(unittest.TestCase):

    @patch("deploy_live.subprocess.run")
    def test_purge_legacy_daemons_success(self, mock_run):
        """Test happy path where wmic commands succeed."""
        mock_run.return_value = MagicMock(returncode=0)

        # This should not raise any exceptions
        deploy_live.purge_legacy_daemons()

        # Verify it was called for each daemon
        daemons = ["sentinel_slow_loop", "chat_gemma", "hermes_orchestrator", "profit_manager", "fastapi_sniper", "risk_agent"]
        self.assertEqual(mock_run.call_count, len(daemons))

    @patch("deploy_live.subprocess.run")
    def test_purge_legacy_daemons_wmic_missing(self, mock_run):
        """Test error path where wmic is not found (e.g. on Linux or missing path)."""
        # Simulate FileNotFoundError which occurs if 'wmic' is not in PATH
        mock_run.side_effect = FileNotFoundError("No such file or directory: 'wmic'")

        # This should not raise any exceptions as they should be caught and swallowed
        try:
            deploy_live.purge_legacy_daemons()
        except FileNotFoundError:
            self.fail("purge_legacy_daemons raised FileNotFoundError unexpectedly!")
        except Exception as e:
            self.fail(f"purge_legacy_daemons raised an unexpected exception: {e}")

        # Verify it attempted to call run for each daemon
        daemons = ["sentinel_slow_loop", "chat_gemma", "hermes_orchestrator", "profit_manager", "fastapi_sniper", "risk_agent"]
        self.assertEqual(mock_run.call_count, len(daemons))

    @patch("deploy_live.subprocess.run")
    def test_purge_legacy_daemons_subprocess_error(self, mock_run):
        """Test error path where wmic fails with an error (but check=False)."""
        # Even if wmic returns non-zero, it shouldn't crash because check=False
        # and we have a general catch-all for any other weirdness.
        mock_run.return_value = MagicMock(returncode=1)

        deploy_live.purge_legacy_daemons()

        daemons = ["sentinel_slow_loop", "chat_gemma", "hermes_orchestrator", "profit_manager", "fastapi_sniper", "risk_agent"]
        self.assertEqual(mock_run.call_count, len(daemons))

    @patch("deploy_live.subprocess.run")
    def test_purge_legacy_daemons_mixed_results(self, mock_run):
        """Test path where some wmic calls succeed and some fail."""
        def side_effect(*args, **kwargs):
            if "sentinel_slow_loop" in args[0][3]:
                return MagicMock(returncode=0)
            if "chat_gemma" in args[0][3]:
                raise Exception("Random subprocess error")
            return MagicMock(returncode=0)

        mock_run.side_effect = side_effect

        # Should not crash
        deploy_live.purge_legacy_daemons()

        daemons = ["sentinel_slow_loop", "chat_gemma", "hermes_orchestrator", "profit_manager", "fastapi_sniper", "risk_agent"]
        self.assertEqual(mock_run.call_count, len(daemons))

if __name__ == "__main__":
    unittest.main()
