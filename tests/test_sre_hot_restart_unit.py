import unittest
from unittest.mock import MagicMock, patch
import sys

# Mocking modules that might fail on Linux or due to missing deps
mock_mt5 = MagicMock()
mock_arctic = MagicMock()
sys.modules['MetaTrader5'] = mock_mt5
sys.modules['arcticdb'] = mock_arctic

import sre_hot_restart

class TestHotRestart(unittest.TestCase):
    @patch('psutil.process_iter')
    def test_kill_logic(self, mock_process_iter):
        # Setup mock processes
        mock_procs = [
            MagicMock(info={'pid': 101, 'name': 'python', 'cmdline': ['python', 'chat_gemma.py']}),
            MagicMock(info={'pid': 102, 'name': 'python', 'cmdline': ['python', 'other.py']}),
            MagicMock(info={'pid': 103, 'name': 'bash', 'cmdline': ['/bin/bash']}),
            MagicMock(info={'pid': 104, 'name': 'python.exe', 'cmdline': ['python', 'sentinel_slow_loop.py']}),
        ]
        mock_process_iter.return_value = mock_procs

        # We need to capture what run_hot_restart does.
        # But run_hot_restart does a lot of other things (mt5, arctic, subprocess).
        # We'll patch those too.

        with patch('sre_hot_restart.mt5') as patched_mt5, \
             patch('sre_hot_restart.Arctic') as patched_arctic, \
             patch('sre_hot_restart.subprocess.Popen') as patched_popen, \
             patch('sre_hot_restart.time.sleep'), \
             patch('builtins.print'):

            patched_mt5.initialize.return_value = True
            patched_mt5.positions_get.return_value = []

            sre_hot_restart.run_hot_restart()

            # Check if kill was called on the right processes
            # proc 101: python + chat_gemma.py -> SHOULD KILL
            # proc 102: python + other.py -> SHOULD NOT KILL
            # proc 103: bash -> SHOULD NOT KILL
            # proc 104: python.exe + sentinel_slow_loop.py -> SHOULD KILL

            mock_procs[0].kill.assert_called_once()
            mock_procs[1].kill.assert_not_called()
            mock_procs[2].kill.assert_not_called()
            mock_procs[3].kill.assert_called_once()

if __name__ == '__main__':
    unittest.main()
