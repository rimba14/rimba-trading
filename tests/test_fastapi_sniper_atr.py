import sys
import asyncio
from unittest import mock
import math
import pytest

# Mocking MetaTrader5 before importing fastapi_sniper
mock_mt5 = mock.Mock()
sys.modules["MetaTrader5"] = mock_mt5

# Mock other dependencies
sys.modules["agents"] = mock.Mock()
sys.modules["agents.risk_agent"] = mock.Mock()
sys.modules["monitor_sentinel"] = mock.Mock()
sys.modules["arcticdb"] = mock.Mock()
sys.modules["pre_execution_gate"] = mock.Mock()
sys.modules["tp_placement_engine"] = mock.Mock()
sys.modules["profit_manager_v28_34"] = mock.Mock()

import fastapi_sniper

def test_get_structural_multiplier():
    assert fastapi_sniper.get_structural_multiplier("EURUSD") == 6.0
    assert fastapi_sniper.get_structural_multiplier("BTCUSD") == 4.0
    assert fastapi_sniper.get_structural_multiplier("NAS100") == 4.0
    assert fastapi_sniper.get_structural_multiplier("XAUUSD") == 4.0

def test_calculate_kelly_lot_unified_atr():
    symbol = "EURUSD"
    conviction = 0.8
    unified_atr = 0.0025

    mock_info = mock.Mock()
    mock_info.digits = 5
    mock_info.point = 0.00001
    mock_info.trade_tick_value = 1.0
    mock_info.trade_tick_size = 0.00001
    mock_info.volume_step = 0.01
    mock_info.volume_min = 0.01
    mock_info.volume_max = 100.0
    mock_mt5.symbol_info.return_value = mock_info

    mock_tick = mock.Mock()
    mock_tick.ask = 1.1000
    mock_tick.bid = 1.0999
    mock_tick.bid_volume = 10.0
    mock_tick.ask_volume = 10.0
    mock_mt5.symbol_info_tick.return_value = mock_tick

    mock_acc = mock.Mock()
    mock_acc.equity = 10000.0
    mock_acc.balance = 10000.0

    with mock.patch("fastapi_sniper.get_cached_account_info", return_value=mock_acc), \
         mock.patch("fastapi_sniper.calculate_structural_atr_d1") as mock_calc_atr, \
         mock.patch("fastapi_sniper.get_structural_multiplier", return_value=6.0):

        # Test with unified ATR
        lot = fastapi_sniper.calculate_kelly_lot(symbol, conviction, current_atr=unified_atr)
        assert lot > 0
        mock_calc_atr.assert_not_called()

        # Test without unified ATR
        mock_calc_atr.return_value = 0.0020
        lot2 = fastapi_sniper.calculate_kelly_lot(symbol, conviction)
        assert lot2 > 0
        mock_calc_atr.assert_called()

@pytest.mark.asyncio
async def test_perform_mt5_trade_unified_atr():
    symbol = "EURUSD"
    direction = "BUY"
    lot = 0.1
    conviction = 0.8
    unified_atr = 0.0025
    alpha_features = {"atr_d1_struct": unified_atr}

    mock_info = mock.Mock()
    mock_info.digits = 5
    mock_info.point = 0.00001
    mock_info.trade_stops_level = 10
    mock_info.volume_step = 0.01
    mock_info.trade_tick_value = 1.0
    mock_info.trade_tick_size = 0.00001
    mock_mt5.symbol_info.return_value = mock_info

    mock_tick = mock.Mock()
    mock_tick.ask = 1.1000
    mock_tick.bid = 1.0999
    mock_tick.bid_volume = 10.0
    mock_tick.ask_volume = 10.0
    mock_mt5.symbol_info_tick.return_value = mock_tick

    mock_mt5.order_send.return_value = mock.Mock(retcode=mock_mt5.TRADE_RETCODE_DONE)
    # The comment must contain SENTINEL_v29.0 to pass verification
    mock_mt5.history_deals_get.return_value = [mock.Mock(comment="SENTINEL_v29.0_MO_TFH4_P0.80")]
    mock_mt5.positions_get.return_value = [mock.Mock(symbol="EURUSD", ticket=123, volume=0.1, type=0, price_open=1.1000, comment="SENTINEL_v29.0_MO_TFH4_P0.80")]

    with mock.patch("fastapi_sniper.run_composite_preflight_checklist", return_value=(True, "Passed")), \
         mock.patch("fastapi_sniper.get_cached_account_info_async", return_value=mock.Mock(balance=10000.0, equity=10000.0, margin_free=10000.0, margin_level=999.0)), \
         mock.patch("fastapi_sniper.calculate_structural_atr_d1") as mock_calc_atr, \
         mock.patch("fastapi_sniper.atomic_sl_tp_modification") as mock_atomic_mod:

        mock_atomic_mod.return_value = asyncio.Future()
        mock_atomic_mod.return_value.set_result(True)

        success = await fastapi_sniper.perform_mt5_trade(symbol, direction, lot, conviction, alpha_features=alpha_features)

        assert success is True
        mock_calc_atr.assert_not_called()

        # Verify first order_send call (initial trade)
        args, kwargs = mock_mt5.order_send.call_args_list[0]
        request = args[0]
        # final_sl_dist = max(0.015, 0.0025, 1.1*0.002, 0.0001) = 0.015
        assert pytest.approx(request["sl"]) == 1.085
