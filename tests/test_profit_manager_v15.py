import pytest
from unittest.mock import MagicMock, patch
import sys

# Mock dependencies before importing
sys.modules['MetaTrader5'] = MagicMock()
sys.modules['git_arctic'] = MagicMock()
sys.modules['gitagent_utils'] = MagicMock()

from agents.profit_manager_v15 import run_profit_manager
import agents.profit_manager_v15 as pm

@patch('agents.profit_manager_v15.mt5')
@patch('agents.profit_manager_v15.logging')
def test_run_profit_manager_init_failure(mock_logging, mock_mt5):
    mock_mt5.initialize.return_value = False

    run_profit_manager()

    mock_logging.error.assert_called_with('MT5 Init Failed')

@pytest.mark.parametrize("regime,expected_multiplier", [
    ("FOREX_USD", 6.0),
    ("FOREX_CROSS", 6.0),
    ("INDEX", 4.0),
    ("COMMODITY", 4.0),
    ("CRYPTO", 4.0),
    ("EQUITY", 3.0),
    ("UNKNOWN", 4.0),
    ("COMMODITY_ALT", 4.0),
])
@patch('agents.profit_manager_v15.utils')
def test_get_asset_multiplier(mock_utils, regime, expected_multiplier):
    mock_utils.get_symbol_regime.return_value = regime

    result = pm.get_asset_multiplier("DUMMY_SYMBOL")

    assert result == expected_multiplier
    mock_utils.get_symbol_regime.assert_called_once_with("DUMMY_SYMBOL")
