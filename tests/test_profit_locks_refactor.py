import os
import sys
from unittest import mock
import pytest
import numpy as np

# Mocking dependencies before importing
mt5_mock = mock.MagicMock()
mt5_mock.ORDER_TYPE_BUY = 0
mt5_mock.ORDER_TYPE_SELL = 1
mt5_mock.TRADE_ACTION_SLTP = 1
mt5_mock.TRADE_RETCODE_DONE = 10009
mt5_mock.TIMEFRAME_M15 = 15
sys.modules['MetaTrader5'] = mt5_mock
sys.modules['MetaTrader5.constants'] = mock.MagicMock()

# Mock arcticdb
sys.modules['arcticdb'] = mock.MagicMock()

sys.path.insert(0, os.getcwd())
import profit_manager_v28_34 as pm

class MockPosition:
    def __init__(self, ticket, symbol, type_, price_open, sl=0.0, tp=0.0, volume=0.1):
        self.ticket = ticket
        self.symbol = symbol
        self.type = type_
        self.price_open = price_open
        self.sl = sl
        self.tp = tp
        self.volume = volume

def test_apply_profit_locks_momentum_flow():
    """Tests the refactored _apply_profit_locks orchestrator for a standard MOMENTUM trade."""
    manager = pm.SentinelProfitManager()

    pos = MockPosition(1001, "EURUSD", 0, 1.1000, sl=1.0900, tp=1.1200)
    ps = pm.PositionState(
        ticket=1001, symbol="EURUSD", direction=0, entry_price=1.1000,
        entry_time=1000000, strategy_type="MOMENTUM"
    )

    mock_info = mock.Mock()
    mock_info.digits = 5

    mock_tick = mock.Mock()
    mock_tick.bid = 1.1180 # Deep in profit
    mock_tick.ask = 1.1181

    # Mock MT5 calls
    with mock.patch("profit_manager_v28_34.mt5.symbol_info", return_value=mock_info) as m_info, \
         mock.patch("profit_manager_v28_34.mt5.symbol_info_tick", return_value=mock_tick) as m_tick, \
         mock.patch("profit_manager_v28_34.normalize_stop", side_effect=lambda s,c,v,**k: v), \
         mock.patch("profit_manager_v28_34.mt5.order_send") as mock_send, \
         mock.patch("profit_manager_v28_34.safe_scale_out", return_value=True):

        # Mock Oracle for Range/Trend regime
        manager._oracle = mock.Mock()
        manager._oracle.get.return_value = {"hmm_state": "TRENDING"}

        # target_tp, modify_tp, d_target, d_guard, trail_allowed, active_regime, is_crypto
        with mock.patch.object(manager, "_calculate_dynamic_tp_and_guards") as mock_calc:
            mock_calc.return_value = (1.1200, False, 0.0200, 0.0160, True, "TRENDING", False)

            manager._apply_profit_locks(
                pos=pos, ps=ps, macro_atr=0.0050,
                sl_mult=2.0, tp_mult=4.0, current_price=1.1180, drawdown=0.01
            )

            # Verify that modification was attempted (trailing)
            assert mock_send.called
            args = mock_send.call_args[0][0]
            assert args["position"] == 1001
            # Killshot trail: d_current (0.0180) >= 0.85 * d_target (0.0170)
            # Trail at 0.5 * ATR (0.0025) behind 1.1180 = 1.1155
            assert args["sl"] == 1.1155

def test_apply_profit_locks_meridian_flow():
    """Tests that MEAN_REVERSION trades hit the meridian exit logic and return early."""
    manager = pm.SentinelProfitManager()

    pos = MockPosition(2002, "EURUSD", 0, 1.1000)
    ps = pm.PositionState(
        ticket=2002, symbol="EURUSD", direction=0, entry_price=1.1000,
        entry_time=1000000, strategy_type="MEAN_REVERSION"
    )

    mock_info = mock.Mock()
    mock_info.digits = 5

    with mock.patch("profit_manager_v28_34.mt5.symbol_info", return_value=mock_info) as m_info, \
         mock.patch("profit_manager_v28_34.mt5.symbol_info_tick") as m_tick, \
         mock.patch.object(manager, "_handle_meridian_exit", return_value=True) as mock_meridian:

        manager._apply_profit_locks(
            pos=pos, ps=ps, macro_atr=0.0050,
            sl_mult=2.0, tp_mult=4.0, current_price=1.1050, drawdown=0.01
        )

        assert m_info.called
        assert m_tick.called
        assert mock_meridian.called

        # Verify that it didn't proceed further by checking if _get_or_init_initial_sl was called
        with mock.patch.object(manager, "_get_or_init_initial_sl") as mock_sl:
             manager._apply_profit_locks(pos, ps, 0.005, 2.0, 4.0, 1.105, 0.01)
             assert not mock_sl.called
