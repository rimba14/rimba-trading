import pytest
from unittest.mock import MagicMock, patch
import sys

# Mock dependencies before importing
sys.modules['MetaTrader5'] = MagicMock()
sys.modules['git_arctic'] = MagicMock()

from agents.profit_manager_v15 import run_profit_manager
import agents.profit_manager_v15 as pm

@patch('agents.profit_manager_v15.mt5')
@patch('agents.profit_manager_v15.logging')
def test_run_profit_manager_init_failure(mock_logging, mock_mt5):
    mock_mt5.initialize.return_value = False

    run_profit_manager()

    mock_logging.error.assert_called_with('MT5 Init Failed')

@patch('agents.profit_manager_v15.mt5')
def test_close_position_no_tick(mock_mt5):
    # Setup
    mock_mt5.symbol_info_tick.return_value = None
    pos = MagicMock()
    pos.symbol = "EURUSD"

    # Execute
    result = pm.close_position(pos, "TEST_REASON")

    # Verify
    assert result is False
    mock_mt5.symbol_info_tick.assert_called_with("EURUSD")

@patch('agents.profit_manager_v15.mt5')
@patch('agents.profit_manager_v15.logging')
def test_close_position_order_send_fail(mock_logging, mock_mt5):
    # Setup
    mock_tick = MagicMock()
    mock_tick.bid = 1.1000
    mock_tick.ask = 1.1005
    mock_mt5.symbol_info_tick.return_value = mock_tick

    mock_res = MagicMock()
    mock_res.retcode = 10001 # Some error code
    mock_mt5.order_send.return_value = mock_res
    mock_mt5.TRADE_RETCODE_DONE = 10000
    mock_mt5.ORDER_TYPE_BUY = 0
    mock_mt5.ORDER_TYPE_SELL = 1
    mock_mt5.TRADE_ACTION_DEAL = 1
    mock_mt5.ORDER_TIME_GTC = 0
    mock_mt5.ORDER_FILLING_IOC = 1

    pos = MagicMock()
    pos.symbol = "EURUSD"
    pos.type = mock_mt5.ORDER_TYPE_BUY
    pos.volume = 0.1
    pos.ticket = 12345

    # Execute
    result = pm.close_position(pos, "TEST_FAIL")

    # Verify
    assert result is False
    mock_logging.error.assert_called()
    assert "Failed to close ticket 12345" in mock_logging.error.call_args[0][0]
