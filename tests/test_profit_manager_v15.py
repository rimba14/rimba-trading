import pytest
from unittest.mock import MagicMock, patch
import sys
import pandas as pd

# Mock dependencies before importing
sys.modules['MetaTrader5'] = MagicMock()
sys.modules['git_arctic'] = MagicMock()

from agents.profit_manager_v15 import run_profit_manager, get_base_atr
import agents.profit_manager_v15 as pm

@patch('agents.profit_manager_v15.mt5')
@patch('agents.profit_manager_v15.logging')
def test_run_profit_manager_init_failure(mock_logging, mock_mt5):
    mock_mt5.initialize.return_value = False

    run_profit_manager()

    mock_logging.error.assert_called_with('MT5 Init Failed')

def test_get_base_atr():
    # Setup mock library and mock item
    mock_lib = MagicMock()
    mock_item = MagicMock()
    mock_item.data = pd.DataFrame({'base_atr': [0.0025]})
    mock_lib.read.return_value = mock_item

    # Verify that get_base_atr correctly retrieves base_atr
    atr = get_base_atr("EURUSD", mock_lib)
    assert atr == 0.0025
    mock_lib.read.assert_called_with("EURUSD_kronos")

def test_get_base_atr_failure():
    mock_lib = MagicMock()
    mock_lib.read.side_effect = Exception("Database error")

    # Verify that get_base_atr returns fallback 0.0 on exception
    atr = get_base_atr("EURUSD", mock_lib)
    assert atr == 0.0

@patch('agents.profit_manager_v15.mt5')
@patch('agents.profit_manager_v15.git_arctic')
def test_run_profit_manager_batch_and_fallback(mock_git_arctic, mock_mt5):
    mock_mt5.initialize.return_value = True

    # Create mock positions and orders
    mock_pos = MagicMock()
    mock_pos.symbol = "EURUSD"
    mock_pos.magic = pm.MAGIC_NUMBER
    mock_mt5.positions_get.return_value = [mock_pos]

    mock_order = MagicMock()
    mock_order.symbol = "GBPUSD"
    mock_order.magic = 142
    mock_order.type = mock_mt5.ORDER_TYPE_BUY_LIMIT
    mock_mt5.orders_get.return_value = [mock_order]

    # Create mock arctic library
    mock_lib = MagicMock()
    mock_store = {'oracle_cache': mock_lib}
    mock_git_arctic.get_arctic.return_value = mock_store

    # Case 1: Batch read succeeds
    mock_kronos = MagicMock()
    mock_kronos.data = pd.DataFrame({'kronos_prob': [0.6], 'base_atr': [0.0012]})
    mock_hmm = MagicMock()
    mock_hmm.data = pd.DataFrame({'state': ['BULL']})

    # Order of read_batch keys should correspond to:
    # keys: ["EURUSD_kronos", "EURUSD_hmm", "GBPUSD_kronos", "GBPUSD_hmm"] in some order
    def mock_read_batch(keys):
        results = []
        for key in keys:
            if "kronos" in key:
                results.append(mock_kronos)
            else:
                results.append(mock_hmm)
        return results

    mock_lib.read_batch.side_effect = mock_read_batch

    # We patch time.sleep to raise exception to break out of while True loop
    with patch('agents.profit_manager_v15.time.sleep', side_effect=ValueError("Break loop")):
        with pytest.raises(ValueError, match="Break loop"):
            run_profit_manager()

    # Verify batch read was called
    mock_lib.read_batch.assert_called_once()

    # Case 2: Batch read fails, falls back to individual read
    mock_lib.reset_mock()
    mock_lib.read_batch.side_effect = Exception("Batch read failed")

    # Individual read mock
    def mock_read(key):
        if "kronos" in key:
            return mock_kronos
        else:
            return mock_hmm
    mock_lib.read.side_effect = mock_read

    with patch('agents.profit_manager_v15.time.sleep', side_effect=ValueError("Break loop")):
        with pytest.raises(ValueError, match="Break loop"):
            run_profit_manager()

    # Verify individual reads were called after batch failed
    assert mock_lib.read.call_count > 0
