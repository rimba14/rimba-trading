import os
import sys
from unittest import mock

# Mocking dependencies before importing anything that uses them
mt5_mock = mock.MagicMock()
mt5_mock.ORDER_TYPE_BUY = 0
mt5_mock.ORDER_TYPE_SELL = 1
sys.modules['MetaTrader5'] = mt5_mock
sys.modules['MetaTrader5.constants'] = mock.MagicMock()

import pytest
import numpy as np

# Adjust path and import profit_manager
sys.path.insert(0, os.getcwd())
import profit_manager_v28_34 as pm

class MockPosition:
    def __init__(self, ticket, symbol, type_, price_open, sl=0.0, tp=0.0, volume=0.01, profit=10.0, time=123456, magic=142):
        self.ticket = ticket
        self.symbol = symbol
        self.type = type_
        self.price_open = price_open
        self.sl = sl
        self.tp = tp
        self.volume = volume
        self.profit = profit
        self.time = time
        self.magic = magic
        self.price_current = price_open + (0.0010 if type_ == 0 else -0.0010)
        self.comment = "SENTINEL_MO_TFH4"

def get_mock_symbol_info(symbol):
    m = mock.Mock()
    m.digits = 5
    m.trade_contract_size = 100000.0
    m.volume_step = 0.01
    m.volume_min = 0.01
    m.trade_stops_level = 10
    m.point = 0.00001
    m.spread = 2
    m.trade_tick_size = 0.00001
    return m

def test_profit_manager_audit_caching():
    # Test that _audit_positions works with our new caching
    manager = pm.SentinelProfitManager()

    mock_positions = [
        MockPosition(101, "EURUSD", 0, 1.1000),
        MockPosition(102, "EURUSD", 0, 1.1005)
    ]

    mock_tick = mock.Mock()
    mock_tick.bid = 1.1010
    mock_tick.ask = 1.1011
    mock_tick.time = 123456789

    mock_info = get_mock_symbol_info("EURUSD")

    with mock.patch("profit_manager_v28_34.mt5.symbol_info_tick", return_value=mock_tick) as mock_mt5_tick, \
         mock.patch("profit_manager_v28_34.mt5.symbol_info", return_value=mock_info) as mock_mt5_info, \
         mock.patch("profit_manager_v28_34.calculate_atr_d1", return_value=0.0050) as mock_atr, \
         mock.patch("profit_manager_v28_34.get_equity_drawdown", return_value=(0.01, 10000.0)), \
         mock.patch("profit_manager_v28_34.get_atr_multipliers", return_value=(2.0, 4.0)), \
         mock.patch.object(manager, "_get_state") as mock_get_state:

        ps_mock = mock.Mock()
        ps_mock.liquidation_sent = False
        ps_mock.entry_atr = 0.0
        ps_mock.is_buy.return_value = True
        ps_mock.profit_r.return_value = 1.0
        ps_mock.entry_time = 123456000
        ps_mock.entry_tf = "H1"
        ps_mock.current_conviction = 0.8
        ps_mock.peak_price = 0.0
        ps_mock.peak_profit_r = 0.0
        mock_get_state.return_value = ps_mock

        manager._oracle = mock.Mock()
        manager._oracle.get.return_value = {"hmm_state": "TREND", "atr": 0.0050, "strategy_type": "MOMENTUM", "conviction": 0.8}

        pm.REGIME_POLL_INTERVAL = 0

        manager._audit_positions(mock_positions, {})

        # Check that MT5 calls were cached (called once for 2 positions of the same symbol)
        assert mock_mt5_tick.call_count == 1
        assert mock_mt5_info.call_count == 1
        assert mock_atr.call_count == 1

def test_naked_sweep_caching():
    manager = pm.SentinelProfitManager()
    pos = MockPosition(103, "GBPUSD", 0, 1.2500, sl=0.0, tp=0.0)

    mock_tick = mock.Mock()
    mock_tick.bid = 1.2505
    mock_tick.ask = 1.2506

    mock_info = get_mock_symbol_info("GBPUSD")

    with mock.patch("profit_manager_v28_34.mt5.symbol_info_tick", return_value=mock_tick) as mock_mt5_tick, \
         mock.patch("profit_manager_v28_34.mt5.symbol_info", return_value=mock_info) as mock_mt5_info, \
         mock.patch("profit_manager_v28_34.calculate_atr_d1", return_value=0.0050) as mock_atr, \
         mock.patch("profit_manager_v28_34.get_safe_atr", side_effect=pm.get_safe_atr) as mock_safe_atr, \
         mock.patch("profit_manager_v28_34.calculate_institutional_hard_stop", return_value=1.2400), \
         mock.patch("profit_manager_v28_34.get_atr_multipliers", return_value=(2.0, 4.0)), \
         mock.patch("profit_manager_v28_34.normalize_stop", side_effect=lambda s,c,v,**k: v), \
         mock.patch("profit_manager_v28_34.mt5.order_send") as mock_send:

        manager._oracle = mock.Mock()
        manager._oracle.get.return_value = {"hmm_state": "TREND", "atr": 0.0050, "conviction": 0.8}

        # Call with pre-fetched data
        manager._naked_sweep(pos, info=mock_info, tick=mock_tick, d1_atr=0.0050)

        # Should NOT call MT5 again
        assert mock_mt5_tick.call_count == 0
        assert mock_mt5_info.call_count == 0

        # Verify get_safe_atr was called with passed info/tick/d1_atr
        mock_safe_atr.assert_called_once()
        _, kwargs = mock_safe_atr.call_args
        assert kwargs['info'] == mock_info
        assert kwargs['tick'] == mock_tick
        assert kwargs['d1_atr'] == 0.0050

def test_liquidation_sent_flag_on_sl_tp_reversal_time_stops():
    # 1. Stop loss broken test
    manager = pm.SentinelProfitManager()

    # We want a BUY position where current_price <= hard_stop_loss (pos.sl)
    pos = MockPosition(201, "EURUSD", 0, 1.1000, sl=1.0950, tp=1.1200, profit=-5.0)

    mock_tick = mock.Mock()
    mock_tick.bid = 1.0940  # Below SL of 1.0950
    mock_tick.ask = 1.0941
    mock_tick.time = 123456789

    mock_info = get_mock_symbol_info("EURUSD")

    with mock.patch("profit_manager_v28_34.mt5.symbol_info_tick", return_value=mock_tick), \
         mock.patch("profit_manager_v28_34.mt5.symbol_info", return_value=mock_info), \
         mock.patch("profit_manager_v28_34.calculate_atr_d1", return_value=0.0050), \
         mock.patch("profit_manager_v28_34.get_equity_drawdown", return_value=(0.01, 10000.0)), \
         mock.patch("profit_manager_v28_34.get_atr_multipliers", return_value=(2.0, 4.0)), \
         mock.patch("profit_manager_v28_34.push_exit_signal") as mock_push, \
         mock.patch("profit_manager_v28_34.market_close", return_value=True) as mock_close:

        ps = manager._get_state(pos)
        assert ps.liquidation_sent is False

        pm.REGIME_POLL_INTERVAL = 0
        manager._oracle = mock.Mock()
        manager._oracle.get.return_value = {"hmm_state": "TREND", "atr": 0.0050, "strategy_type": "MOMENTUM", "conviction": 0.8}

        manager._audit_positions([pos], {})

        # Assert that exit signal was sent, market closed, and liquidation_sent flag is set!
        mock_push.assert_called_with(pos, "PHYSICAL_STOP_LOSS_BROKEN")
        mock_close.assert_called_with(pos, "PHYSICAL_STOP_LOSS_BROKEN")
        assert ps.liquidation_sent is True
        assert ps.last_liquidation_ts > 0

    # 2. Regime inversion test
    manager_regime = pm.SentinelProfitManager()
    pos_regime = MockPosition(202, "EURUSD", 0, 1.1000, sl=1.0900, tp=1.1200, profit=-5.0)

    mock_tick_regime = mock.Mock()
    mock_tick_regime.bid = 1.1010
    mock_tick_regime.ask = 1.1011
    mock_tick_regime.time = 123456789

    with mock.patch("profit_manager_v28_34.mt5.symbol_info_tick", return_value=mock_tick_regime), \
         mock.patch("profit_manager_v28_34.mt5.symbol_info", return_value=mock_info), \
         mock.patch("profit_manager_v28_34.calculate_atr_d1", return_value=0.0050), \
         mock.patch("profit_manager_v28_34.get_equity_drawdown", return_value=(0.01, 10000.0)), \
         mock.patch("profit_manager_v28_34.get_atr_multipliers", return_value=(2.0, 4.0)), \
         mock.patch("profit_manager_v28_34.push_exit_signal") as mock_push, \
         mock.patch("profit_manager_v28_34.market_close", return_value=True) as mock_close:

        ps = manager_regime._get_state(pos_regime)
        assert ps.liquidation_sent is False

        manager_regime._oracle = mock.Mock()
        # Regime state set to inversion
        manager_regime._oracle.get.return_value = {"hmm_state": "STRUCTURAL_REGIME_INVERSION", "atr": 0.0050, "strategy_type": "MOMENTUM", "conviction": 0.8}

        manager_regime._audit_positions([pos_regime], {})

        mock_push.assert_called_with(pos_regime, "ORACLE_REGIME_INVERSION_VERIFIED")
        mock_close.assert_called_with(pos_regime, "ORACLE_REGIME_INVERSION_VERIFIED")
        assert ps.liquidation_sent is True
        assert ps.last_liquidation_ts > 0

    # 3. Meridian Exit test
    manager_meridian = pm.SentinelProfitManager()
    pos_meridian = MockPosition(203, "EURUSD", 0, 1.1000, sl=1.0900, tp=1.1200, profit=-5.0)
    # We want a MEAN_REVERSION strategy type to trigger Meridian exits
    pos_meridian.comment = "SENTINEL_MR_TFH4"

    mock_tick_meridian = mock.Mock()
    mock_tick_meridian.bid = 1.1050
    mock_tick_meridian.ask = 1.1051
    mock_tick_meridian.time = 123456789

    # 50 candles where closing prices rise above BB mid or similar
    rates_mock = np.array([
        (12345, 1.1000, 1.1010, 1.0990, 1.1000, 10, 10, 10)
    ] * 50, dtype=[('time', '<i8'), ('open', '<f8'), ('high', '<f8'), ('low', '<f8'), ('close', '<f8'), ('tick_volume', '<i8'), ('spread', '<i4'), ('real_volume', '<i8')])

    with mock.patch("profit_manager_v28_34.mt5.symbol_info_tick", return_value=mock_tick_meridian), \
         mock.patch("profit_manager_v28_34.mt5.symbol_info", return_value=mock_info), \
         mock.patch("profit_manager_v28_34.mt5.copy_rates_from_pos", return_value=rates_mock), \
         mock.patch("profit_manager_v28_34.market_close", return_value=True) as mock_close:

        ps = manager_meridian._get_state(pos_meridian)
        assert ps.strategy_type == "MEAN_REVERSION"
        assert ps.liquidation_sent is False

        # Calls _apply_profit_locks which will trigger Meridian target check
        manager_meridian._apply_profit_locks(pos_meridian, ps, 0.0050, 2.0, 4.0, 1.1050, 0.01)

        # Assert that market_close was called and liquidation_sent is set
        mock_close.assert_called_once()
        assert ps.liquidation_sent is True
        assert ps.last_liquidation_ts > 0

    # 4. Zeta Time-stop exit test
    manager_zeta = pm.SentinelProfitManager()
    pos_zeta = MockPosition(204, "EURUSD", 0, 1.1000, sl=1.0900, tp=1.1200, profit=-5.0)
    ps = manager_zeta._get_state(pos_zeta)
    assert ps.liquidation_sent is False

    with mock.patch("profit_manager_v28_34.mt5.position_get", return_value=[pos_zeta]), \
         mock.patch("profit_manager_v28_34.market_close", return_value=True) as mock_close:

        manager_zeta._queue_time_stop_exit(204, "EURUSD", ps)

        mock_close.assert_called_once()
        assert ps.liquidation_sent is True
        assert ps.last_liquidation_ts > 0
