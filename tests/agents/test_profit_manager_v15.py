import pytest
from unittest.mock import patch, MagicMock
import sys

# Mock out git_arctic, MT5, and os modules before importing profit_manager_v15
sys.modules['git_arctic'] = MagicMock()
mock_mt5 = MagicMock()
sys.modules['MetaTrader5'] = mock_mt5
sys.modules['gitagent_utils'] = MagicMock()

# Setup standard MT5 constants on mock_mt5
mock_mt5.initialize.return_value = True
mock_mt5.ORDER_TYPE_BUY = 0
mock_mt5.ORDER_TYPE_SELL = 1
mock_mt5.ORDER_TYPE_BUY_LIMIT = 2
mock_mt5.ORDER_TYPE_SELL_LIMIT = 3
mock_mt5.TRADE_ACTION_DEAL = 1
mock_mt5.TRADE_ACTION_SLTP = 6
mock_mt5.TRADE_ACTION_MODIFY = 7
mock_mt5.ORDER_TIME_GTC = 0
mock_mt5.ORDER_FILLING_IOC = 2
mock_mt5.TRADE_RETCODE_DONE = 10009

import agents.profit_manager_v15 as pm

# Helper class to mock pandas DataFrame-like objects without importing pandas
class MockData:
    def __init__(self, row_dict):
        self.row_dict = row_dict

    @property
    def iloc(self):
        class ILoc:
            def __getitem__(_, idx):
                return self.row_dict
        return ILoc()

def test_get_asset_multiplier_forex_usd():
    with patch('agents.profit_manager_v15.utils.get_symbol_regime', return_value='FOREX_USD'):
        assert pm.get_asset_multiplier('EURUSD') == 6.0

def test_get_asset_multiplier_forex_cross():
    with patch('agents.profit_manager_v15.utils.get_symbol_regime', return_value='FOREX_CROSS'):
        assert pm.get_asset_multiplier('EURGBP') == 6.0

def test_get_asset_multiplier_index():
    with patch('agents.profit_manager_v15.utils.get_symbol_regime', return_value='INDEX'):
        assert pm.get_asset_multiplier('SPX500') == 4.0

def test_get_asset_multiplier_commodity():
    with patch('agents.profit_manager_v15.utils.get_symbol_regime', return_value='COMMODITY'):
        assert pm.get_asset_multiplier('XAUUSD') == 4.0

def test_get_asset_multiplier_crypto():
    with patch('agents.profit_manager_v15.utils.get_symbol_regime', return_value='CRYPTO'):
        assert pm.get_asset_multiplier('BTCUSD') == 4.0

def test_get_asset_multiplier_equity():
    with patch('agents.profit_manager_v15.utils.get_symbol_regime', return_value='EQUITY'):
        assert pm.get_asset_multiplier('AAPL') == 3.0

def test_get_asset_multiplier_default():
    with patch('agents.profit_manager_v15.utils.get_symbol_regime', return_value='UNKNOWN'):
        assert pm.get_asset_multiplier('UNKNOWN_SYMBOL') == 4.0

def test_get_base_atr_success():
    mock_lib = MagicMock()
    mock_item = MagicMock()
    mock_item.data = MockData({"base_atr": 0.0015})
    mock_lib.read.return_value = mock_item

    atr = pm.get_base_atr("EURUSD", lib=mock_lib)
    assert atr == 0.0015
    mock_lib.read.assert_called_with("EURUSD_kronos")

def test_get_base_atr_failure():
    mock_lib = MagicMock()
    mock_lib.read.side_effect = Exception("DB connection error")

    atr = pm.get_base_atr("EURUSD", lib=mock_lib)
    assert atr == 0.0

def test_audit_and_manage_position_regime_inversion():
    mock_logger = MagicMock()
    mock_lib = MagicMock()
    mock_k_item = MagicMock()
    mock_h_item = MagicMock()
    mock_k_item.data = MockData({"kronos_prob": 0.8, "base_atr": 0.0010})
    mock_h_item.data = MockData({"state": "BEAR"})

    def read_side_effect(key):
        if "kronos" in key:
            return mock_k_item
        elif "hmm" in key:
            return mock_h_item
        return None
    mock_lib.read.side_effect = read_side_effect

    mock_pos = MagicMock()
    mock_pos.symbol = "EURUSD"
    mock_pos.type = mock_mt5.ORDER_TYPE_BUY
    mock_pos.ticket = 123456
    mock_pos.volume = 1.0

    with patch('agents.profit_manager_v15.close_position') as mock_close:
        pm.audit_and_manage_position(mock_pos, mock_lib, mock_logger)
        mock_close.assert_called_once_with(mock_pos, "REGIME_INVERSION_BEAR")

def test_audit_and_manage_position_conviction_decay():
    mock_logger = MagicMock()
    mock_lib = MagicMock()
    mock_k_item = MagicMock()
    mock_h_item = MagicMock()
    mock_k_item.data = MockData({"kronos_prob": 0.51, "base_atr": 0.0010})
    mock_h_item.data = MockData({"state": "BULL"})

    def read_side_effect(key):
        if "kronos" in key:
            return mock_k_item
        elif "hmm" in key:
            return mock_h_item
        return None
    mock_lib.read.side_effect = read_side_effect

    mock_pos = MagicMock()
    mock_pos.symbol = "EURUSD"
    mock_pos.type = mock_mt5.ORDER_TYPE_BUY
    mock_pos.ticket = 123456
    mock_pos.volume = 1.0

    with patch('agents.profit_manager_v15.close_position') as mock_close:
        pm.audit_and_manage_position(mock_pos, mock_lib, mock_logger)
        # conviction of 0.51 -> score = |0.51-0.5|+0.5 = 0.51 < 0.55
        mock_close.assert_called_once_with(mock_pos, "CONVICTION_DECAY_0.510")

def test_audit_and_heal_pending_orders_success():
    mock_logger = MagicMock()
    mock_lib = MagicMock()
    mock_order = MagicMock()
    mock_order.magic = 142
    mock_order.type = mock_mt5.ORDER_TYPE_BUY_LIMIT
    mock_order.symbol = "EURUSD"
    mock_order.ticket = 99999
    mock_order.price_open = 1.1000
    mock_order.sl = 0.0
    mock_order.tp = 1.1500
    mock_order.type_time = mock_mt5.ORDER_TIME_GTC
    mock_order.type_filling = mock_mt5.ORDER_FILLING_IOC

    mock_mt5.orders_get.return_value = [mock_order]

    # Mock return from get_base_atr and multiplier
    mock_k_item = MagicMock()
    mock_k_item.data = MockData({"base_atr": 0.0010})
    mock_lib.read.return_value = mock_k_item

    mock_res = MagicMock()
    mock_res.retcode = mock_mt5.TRADE_RETCODE_DONE
    mock_mt5.order_send.return_value = mock_res

    with patch('agents.profit_manager_v15.get_asset_multiplier', return_value=6.0):
        pm.audit_and_heal_pending_orders(mock_lib, mock_logger)

        # Expected base_atr = 0.0010 * multiplier (6.0) = 0.0060
        # For BUY_LIMIT, direction = -1, healed_sl = 1.1000 - 0.0060 = 1.0940
        mock_mt5.order_send.assert_called_once_with({
            "action": mock_mt5.TRADE_ACTION_MODIFY,
            "order": 99999,
            "price": 1.1000,
            "sl": 1.0940,
            "tp": 1.1500,
            "type_time": mock_mt5.ORDER_TIME_GTC,
            "type_filling": mock_mt5.ORDER_FILLING_IOC
        })
