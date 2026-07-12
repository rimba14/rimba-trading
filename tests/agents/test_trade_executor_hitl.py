import pytest
from unittest.mock import MagicMock, patch, mock_open
import sys
import json
import importlib

# Mock mcp to preserve decorators
mock_mcp = MagicMock()
def mock_tool(*args, **kwargs):
    return lambda func: func
mock_mcp.tool = mock_tool

# Mock dependencies before importing the module
sys.modules['MetaTrader5'] = MagicMock()
sys.modules['gitagent_utils'] = MagicMock()
sys.modules['mcp'] = MagicMock()
sys.modules['mcp.server'] = MagicMock()
sys.modules['mcp.server.fastmcp'] = MagicMock()
# Use a lambda that returns our mock_mcp to ensure it works when called
sys.modules['mcp.server.fastmcp'].FastMCP = lambda *args, **kwargs: mock_mcp

import agents.trade_executor_mcp as te
# Force reload to ensure mocks are applied
importlib.reload(te)

class MockRates:
    def __init__(self, data):
        self.data = data
    def __len__(self):
        return len(self.data['high'])
    def __getitem__(self, key):
        return self.data[key]

def test_execute_trade_hitl_rejection():
    # Mock MT5 return values to pass internal checks
    with patch('MetaTrader5.initialize', return_value=True), \
         patch('MetaTrader5.symbol_info') as mock_info, \
         patch('MetaTrader5.symbol_info_tick') as mock_tick, \
         patch('MetaTrader5.account_info') as mock_account, \
         patch('MetaTrader5.positions_get', return_value=[]), \
         patch('MetaTrader5.copy_rates_from_pos') as mock_rates, \
         patch('agents.trade_executor_mcp.get_dynamic_risk_params') as mock_params, \
         patch('agents.trade_executor_mcp.get_asset_multiplier', return_value=4.0), \
         patch('os.path.exists', return_value=True), \
         patch('builtins.open', mock_open()):

        mock_params.return_value = {
            "epistemic_gate": 0.82,
            "kelly_fraction": 0.25,
            "virtual_sl_multiplier": None
        }

        info = MagicMock()
        info.trade_tick_value = 1.0
        info.trade_tick_size = 0.00001
        info.point = 0.00001
        info.volume_min = 0.01
        info.volume_step = 0.01
        info.volume_max = 100.0
        info.trade_stops_level = 5
        mock_info.return_value = info

        tick = MagicMock()
        tick.ask = 1.1000
        tick.bid = 1.0995
        mock_tick.return_value = tick

        account = MagicMock()
        account.equity = 10000.0
        mock_account.return_value = account

        # Mock rates as an object that supports len() and item access
        mock_rates.return_value = MockRates({
            'high': [1.2]*100,
            'low': [1.0]*100,
            'close': [1.1]*100
        })

        # The execute_trade function should now be the original function, not a mock
        result_json = te.execute_trade("EURUSD", 0.9, "STABLE")

        # Verification that it is indeed a string and contains expected values
        assert isinstance(result_json, str)
        result = json.loads(result_json)

        assert result.get("status") == "REJECTED"
        assert result.get("reason") == "AUTONOMOUS_EXECUTION_BLOCKED_HITL"
        assert result.get("symbol") == "EURUSD"
