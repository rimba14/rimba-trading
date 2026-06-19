import unittest
from unittest.mock import patch, mock_open
from pathlib import Path
import sys
import os

# Ensure we can import the module
sys.path.append(os.getcwd())

# Mock MetaTrader5 before importing ActionLayer
from unittest.mock import MagicMock
mock_mt5 = MagicMock()
sys.modules["MetaTrader5"] = mock_mt5
sys.modules["gitagent_utils"] = MagicMock()
sys.modules["gitagent_execute_sor"] = MagicMock()
sys.modules["timesfm_bridge"] = MagicMock()
sys.modules["profit_manager_v28_34"] = MagicMock()
sys.modules["gitagent_types"] = MagicMock()
sys.modules["verification_layer"] = MagicMock()
sys.modules["broker_client"] = MagicMock()

from gitagent_action_layer import ActionLayer

class TestActionLayerBanList(unittest.TestCase):
    def test_load_ban_list_success(self):
        """Test that ban list is correctly loaded from a mock file."""
        mock_wiki_content = (
            "# Trading Wiki\n"
            "## Banned Assets\n"
            "- ⚠️ TOXIC: **EURUSD** - High volatility during news\n"
            "- ⚠️ TOXIC: **BTCUSD** - Manipulative spikes\n"
            "- ✅ SAFE: **USDJPY** - Stable liquid asset\n"
            "- ⚠️ TOXIC: **XAUUSD** - Avoid during gold rush\n"
        )

        with patch("pathlib.Path.exists", return_value=True):
            with patch("pathlib.Path.open", mock_open(read_data=mock_wiki_content)):
                # We need to re-instantiate or manually call the method since it's called in __init__
                al = ActionLayer()
                self.assertEqual(al.ban_list, ["EURUSD", "BTCUSD", "XAUUSD"])

    def test_load_ban_list_file_not_found(self):
        """Test that ban list is empty if file does not exist."""
        with patch("pathlib.Path.exists", return_value=False):
            al = ActionLayer()
            self.assertEqual(al.ban_list, [])

    def test_load_ban_list_empty_file(self):
        """Test that ban list is empty if file is empty."""
        with patch("pathlib.Path.exists", return_value=True):
            with patch("pathlib.Path.open", mock_open(read_data="")):
                al = ActionLayer()
                self.assertEqual(al.ban_list, [])

if __name__ == "__main__":
    unittest.main()
