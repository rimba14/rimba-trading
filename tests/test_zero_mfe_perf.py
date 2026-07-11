import sys
import time
import asyncio
from unittest import mock
import pytest

# Ensure MetaTrader5 and other modules are mocked before importing fastapi_sniper
mock_mt5 = mock.Mock()
sys.modules["MetaTrader5"] = mock_mt5

mock_risk_agent = mock.Mock()
sys.modules["agents"] = mock.Mock()
sys.modules["agents.risk_agent"] = mock_risk_agent

import fastapi_sniper

@pytest.mark.asyncio
async def test_zero_mfe_static_ticks_performance():
    # Setup standard preflight mocks
    mock_acc = mock.Mock()
    mock_acc.equity = 10000.0
    mock_acc.balance = 10000.0

    mock_info = mock.Mock()
    mock_info.digits = 5
    mock_info.point = 0.00001
    mock_info.trade_tick_value = 1.0
    mock_info.trade_tick_size = 0.00001
    mock_info.volume_step = 0.01
    mock_info.volume_min = 0.01
    mock_info.volume_max = 100.0
    mock_info.trade_stops_level = 10

    mock_mt5.symbol_info.return_value = mock_info

    # Mock the tick with a static timestamp
    mock_tick = mock.Mock()
    mock_tick.ask = 1.1000
    mock_tick.bid = 1.0999
    mock_tick.time_msc = 1234567890
    mock_tick.time = 1234567
    mock_mt5.symbol_info_tick.return_value = mock_tick

    # Mock copy_ticks_from returning ticks with flat price (no momentum)
    flat_ticks = [
        {'ask': 1.1000, 'bid': 1.0999},
        {'ask': 1.1000, 'bid': 1.0999},
        {'ask': 1.1000, 'bid': 1.0999},
        {'ask': 1.1000, 'bid': 1.0999},
        {'ask': 1.1000, 'bid': 1.0999},
    ]
    mock_mt5.copy_ticks_from.return_value = flat_ticks

    # Reset call counts
    mock_mt5.copy_ticks_from.reset_mock()
    mock_mt5.symbol_info_tick.reset_mock()

    with mock.patch("fastapi_sniper.get_cached_account_info_async", return_value=mock_acc), \
         mock.patch("fastapi_sniper.calculate_structural_atr_d1", return_value=0.0020), \
         mock.patch("fastapi_sniper.get_structural_multiplier", return_value=6.0):

        # Call composite preflight checklist
        passed, reason = await fastapi_sniper.run_composite_preflight_checklist(
            symbol="EURUSD",
            direction="BUY",
            lot=0.1,
            conviction=0.8,
            vpin=0.1,
            wasserstein_state="BULL",
            xgb_p=0.75,
            ddqn_p=0.75,
        )

        assert not passed
        assert "Point 11 Fail" in reason

        copy_ticks_count = mock_mt5.copy_ticks_from.call_count
        symbol_info_tick_count = mock_mt5.symbol_info_tick.call_count

        # Verify optimized behavior: copy_ticks_from called only once because ticks are static
        assert copy_ticks_count == 1
        # Verify symbol_info_tick is called to poll for new ticks (1 for initial check + 5 for the retry loop)
        assert symbol_info_tick_count == 6


@pytest.mark.asyncio
async def test_zero_mfe_dynamic_ticks_confirmation():
    # Setup standard preflight mocks
    mock_acc = mock.Mock()
    mock_acc.equity = 10000.0
    mock_acc.balance = 10000.0

    mock_info = mock.Mock()
    mock_info.digits = 5
    mock_info.point = 0.00001
    mock_info.trade_tick_value = 1.0
    mock_info.trade_tick_size = 0.00001
    mock_info.volume_step = 0.01
    mock_info.volume_min = 0.01
    mock_info.volume_max = 100.0
    mock_info.trade_stops_level = 10

    mock_mt5.symbol_info.return_value = mock_info

    # We will simulate ticks changing timestamp each call
    tick_times = [10000001, 10000002, 10000003]
    tick_call_idx = 0

    def mock_info_tick(sym):
        nonlocal tick_call_idx
        t = mock.Mock()
        # Set bid and ask equal to make current_spread = 0 to pass Point 12
        t.ask = 1.1000
        t.bid = 1.1000
        t.time_msc = tick_times[min(tick_call_idx, len(tick_times)-1)]
        t.time = t.time_msc
        tick_call_idx += 1
        return t

    mock_mt5.symbol_info_tick.side_effect = mock_info_tick

    # We will simulate the first copy_ticks_from having NO momentum
    # and the second copy_ticks_from HAVING BUY momentum (last ask > first ask)
    no_momentum_ticks = [
        {'ask': 1.1000, 'bid': 1.0999},
        {'ask': 1.1000, 'bid': 1.0999},
        {'ask': 1.1000, 'bid': 1.0999},
        {'ask': 1.1000, 'bid': 1.0999},
        {'ask': 1.1000, 'bid': 1.0999},
    ]
    momentum_ticks = [
        {'ask': 1.1000, 'bid': 1.0999},
        {'ask': 1.1001, 'bid': 1.1000},
        {'ask': 1.1002, 'bid': 1.1001},
        {'ask': 1.1003, 'bid': 1.1002},
        {'ask': 1.1005, 'bid': 1.1004},  # clearly has momentum (1.1005 > 1.1000)
    ]

    ticks_call_idx = 0
    def mock_copy_ticks(sym, dt, count, type):
        nonlocal ticks_call_idx
        res = no_momentum_ticks if ticks_call_idx == 0 else momentum_ticks
        ticks_call_idx += 1
        return res

    mock_mt5.copy_ticks_from.side_effect = mock_copy_ticks

    # Reset call counts
    mock_mt5.copy_ticks_from.reset_mock()
    mock_mt5.symbol_info_tick.reset_mock()

    with mock.patch("fastapi_sniper.get_cached_account_info_async", return_value=mock_acc), \
         mock.patch("fastapi_sniper.calculate_structural_atr_d1", return_value=0.0020), \
         mock.patch("fastapi_sniper.get_structural_multiplier", return_value=6.0), \
         mock.patch("fastapi_sniper.is_wall5_macro_blackout", return_value=(False, "")), \
         mock.patch("fastapi_sniper.get_daily_drawdown_async", return_value=0.0), \
         mock.patch("fastapi_sniper.is_consec_losses_paused", return_value=(False, 0.0)):

        # Call composite preflight checklist
        passed, reason = await fastapi_sniper.run_composite_preflight_checklist(
            symbol="EURUSD",
            direction="BUY",
            lot=0.1,
            conviction=0.8,
            vpin=0.1,
            wasserstein_state="BULL",
            xgb_p=0.75,
            ddqn_p=0.75,
        )

        # It should succeed now because on the second attempt momentum is confirmed!
        assert passed, f"Preflight checklist failed: {reason}"
        assert "Point 11 Fail" not in reason

        # copy_ticks_from should be called exactly twice:
        # attempt 1: no momentum
        # attempt 2: momentum confirmed
        assert mock_mt5.copy_ticks_from.call_count == 2
