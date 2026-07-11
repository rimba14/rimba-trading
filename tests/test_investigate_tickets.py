import os
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from collections import deque

# Import the investigate function
from scratch.investigate_tickets import investigate

class TestInvestigateTickets(unittest.TestCase):
    def setUp(self):
        # Create a temporary log file
        self.temp_log_fd, self.temp_log_path = tempfile.mkstemp(suffix=".log")
        os.close(self.temp_log_fd)

    def tearDown(self):
        # Clean up temporary log file
        if os.path.exists(self.temp_log_path):
            os.remove(self.temp_log_path)

    @patch('scratch.investigate_tickets.mt5')
    @patch('sys.stdout')
    def test_investigate_log_scanning(self, mock_stdout, mock_mt5):
        # Mock mt5 to be None or not initialized to bypass MT5 checking safely
        mock_mt5.initialize.return_value = False

        # Write mock logs to the temp log file
        # One of our target tickets is 1286047526, another is 1286047548
        with open(self.temp_log_path, 'w', encoding='utf-8') as f:
            f.write("Some unrelated log line 1\n")
            f.write("Log line with ticket 1286047526: executing trade\n")
            f.write("Some unrelated log line 2\n")
            f.write("Another line with ticket 1286047526: order filled\n")
            f.write("Log line with ticket 1286047548: success\n")

        # Capture print calls
        print_calls = []
        def mock_print(*args, **kwargs):
            print_calls.append(" ".join(str(arg) for arg in args))

        with patch('builtins.print', side_effect=mock_print):
            investigate(log_path=self.temp_log_path)

        # Print calls should contain match headers and lines
        output_str = "\n".join(print_calls)

        # Verify total matches were tracked correctly
        self.assertIn("Log matches for 1286047526: 2", output_str)
        self.assertIn("Log matches for 1286047548: 1", output_str)

        # Verify matched log lines printed
        self.assertIn("Log line with ticket 1286047526: executing trade", output_str)
        self.assertIn("Another line with ticket 1286047526: order filled", output_str)
        self.assertIn("Log line with ticket 1286047548: success", output_str)

    @patch('scratch.investigate_tickets.mt5')
    def test_memory_safety_via_deque(self, mock_mt5):
        # Mock mt5 to prevent actual connection attempt
        mock_mt5.initialize.return_value = False

        # Generate a massive number of matching log lines (e.g., 20 matches)
        # and verify only up to 5 are kept in the deque, but total count is tracked.
        with open(self.temp_log_path, 'w', encoding='utf-8') as f:
            for i in range(20):
                f.write(f"Match {i} for ticket 1286047526\n")

        print_calls = []
        def mock_print(*args, **kwargs):
            print_calls.append(" ".join(str(arg) for arg in args))

        with patch('builtins.print', side_effect=mock_print):
            investigate(log_path=self.temp_log_path)

        output_str = "\n".join(print_calls)

        # Ensure the printed total matches count is 20
        self.assertIn("Log matches for 1286047526: 20", output_str)

        # Ensure only the last 5 logs (Match 15 through Match 19) are printed
        self.assertNotIn("Match 0 for ticket 1286047526", output_str)
        self.assertNotIn("Match 14 for ticket 1286047526", output_str)
        self.assertIn("Match 15 for ticket 1286047526", output_str)
        self.assertIn("Match 19 for ticket 1286047526", output_str)

    @patch('scratch.investigate_tickets.mt5')
    def test_file_not_found_handling(self, mock_mt5):
        mock_mt5.initialize.return_value = False

        print_calls = []
        def mock_print(*args, **kwargs):
            print_calls.append(" ".join(str(arg) for arg in args))

        with patch('builtins.print', side_effect=mock_print):
            investigate(log_path="non_existent_file.log")

        output_str = "\n".join(print_calls)
        self.assertIn("Log file not found at: non_existent_file.log", output_str)

if __name__ == '__main__':
    unittest.main()
