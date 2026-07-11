import sys
from unittest import mock
import math
import pytest

# Mocking MetaTrader5 before importing fastapi_sniper
mock_mt5 = mock.Mock()
sys.modules["MetaTrader5"] = mock_mt5

# Mock agents.risk_agent
mock_risk_agent = mock.Mock()
sys.modules["agents"] = mock.Mock()
sys.modules["agents.risk_agent"] = mock_risk_agent

import fastapi_sniper

def test_get_structural_multiplier():
    assert fastapi_sniper.get_structural_multiplier("EURUSD") == 6.0
    assert fastapi_sniper.get_structural_multiplier("BTCUSD") == 4.0
    assert fastapi_sniper.get_structural_multiplier("NAS100") == 4.0
    assert fastapi_sniper.get_structural_multiplier("XAUUSD") == 4.0

def test_calculate_kelly_lot_unified_atr():
    symbol = "EURUSD"
    conviction = 0.8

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

    with mock.patch("fastapi_sniper.get_cached_account_info", return_value=mock_acc),          mock.patch("fastapi_sniper.calculate_structural_atr_d1", return_value=0.0020),          mock.patch("fastapi_sniper.get_structural_multiplier", return_value=6.0),          mock.patch("agents.risk_agent.calculate_volatility_scalar", return_value=1.0):

        lot = fastapi_sniper.calculate_kelly_lot(symbol, conviction)
        assert lot > 0
        assert lot == 0.08

@pytest.mark.asyncio
async def test_run_composite_preflight_checklist_point11_momentum_success():
    # Setup mocks
    mock_acc = mock.Mock()
    mock_acc.balance = 10000.0
    mock_acc.equity = 10000.0

    mock_info = mock.Mock()
    mock_info.volume_min = 0.01
    mock_info.trade_tick_value = 1.0
    mock_info.trade_tick_size = 0.00001
    mock_info.point = 0.00001

    mock_tick = mock.Mock()
    mock_tick.ask = 1.1000
    mock_tick.bid = 1.0999

    # Successful momentum check (last_val - first_val > 0 for BUY)
    mock_ticks_success = [
        {"ask": 1.1000, "bid": 1.0999},
        {"ask": 1.1001, "bid": 1.1000},
        {"ask": 1.1002, "bid": 1.1001},
        {"ask": 1.1003, "bid": 1.1002},
        {"ask": 1.1005, "bid": 1.1004}
    ]

    mock_mt5.symbol_info.return_value = mock_info
    mock_mt5.symbol_info_tick.return_value = mock_tick
    mock_mt5.copy_ticks_from.return_value = mock_ticks_success

    with mock.patch("fastapi_sniper.get_cached_account_info_async", return_value=mock_acc), \
         mock.patch("fastapi_sniper.calculate_structural_atr_d1", return_value=0.0020), \
         mock.patch("fastapi_sniper.get_structural_multiplier", return_value=6.0):

        passed, reason = await fastapi_sniper.run_composite_preflight_checklist(
            symbol="EURUSD",
            direction="BUY",
            lot=0.1,
            conviction=0.8,
            vpin=0.1,
            wasserstein_state="BULL",
            xgb_p=0.8,
            ddqn_p=0.8
        )

        # If momentum succeeds, it moves past Point 11. Point 12 or 13 may still fail,
        # but Point 11 should NOT be the failure reason.
        assert "Point 11 Fail" not in reason

@pytest.mark.asyncio
async def test_run_composite_preflight_checklist_point11_momentum_failure():
    # Setup mocks
    mock_acc = mock.Mock()
    mock_acc.balance = 10000.0
    mock_acc.equity = 10000.0

    mock_info = mock.Mock()
    mock_info.volume_min = 0.01
    mock_info.trade_tick_value = 1.0
    mock_info.trade_tick_size = 0.00001
    mock_info.point = 0.00001

    mock_tick = mock.Mock()
    mock_tick.ask = 1.1000
    mock_tick.bid = 1.0999

    # Failed momentum check (last_val - first_val <= 0 for BUY)
    mock_ticks_failure = [
        {"ask": 1.1000, "bid": 1.0999},
        {"ask": 1.0999, "bid": 1.0998},
        {"ask": 1.0998, "bid": 1.0997},
        {"ask": 1.0997, "bid": 1.0996},
        {"ask": 1.0995, "bid": 1.0994}
    ]

    mock_mt5.symbol_info.return_value = mock_info
    mock_mt5.symbol_info_tick.return_value = mock_tick
    mock_mt5.copy_ticks_from.return_value = mock_ticks_failure

    with mock.patch("fastapi_sniper.get_cached_account_info_async", return_value=mock_acc), \
         mock.patch("fastapi_sniper.calculate_structural_atr_d1", return_value=0.0020), \
         mock.patch("fastapi_sniper.get_structural_multiplier", return_value=6.0):

        passed, reason = await fastapi_sniper.run_composite_preflight_checklist(
            symbol="EURUSD",
            direction="BUY",
            lot=0.1,
            conviction=0.8,
            vpin=0.1,
            wasserstein_state="BULL",
            xgb_p=0.8,
            ddqn_p=0.8
        )

        assert passed is False
        assert "Point 11 Fail" in reason
