import sys
from unittest import mock
import math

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


def test_run_composite_preflight_checklist_success():
    import asyncio
    symbol = "EURUSD"

    mock_acc = mock.Mock()
    mock_acc.equity = 10000.0
    mock_acc.balance = 10000.0

    mock_info = mock.Mock()
    mock_info.digits = 5
    mock_info.point = 0.00001
    mock_info.trade_tick_value = 1.0
    mock_info.trade_tick_size = 0.00001
    mock_info.volume_min = 0.01
    mock_info.volume_max = 100.0
    mock_info.swap_long = -0.5
    mock_info.swap_short = -0.5
    mock_info.trade_stops_level = 10
    mock_mt5.symbol_info.return_value = mock_info

    async def run_test():
        with mock.patch("fastapi_sniper.get_cached_account_info_async", return_value=mock_acc), \
             mock.patch("fastapi_sniper.calculate_structural_atr_d1", return_value=0.0020), \
             mock.patch("fastapi_sniper.get_structural_multiplier", return_value=6.0), \
             mock.patch("fastapi_sniper.is_in_jpy_blackout", return_value=False), \
             mock.patch("fastapi_sniper.is_in_metals_macro_blackout", return_value=False), \
             mock.patch("fastapi_sniper.is_wall5_macro_blackout", return_value=(False, "")), \
             mock.patch("fastapi_sniper.get_daily_drawdown_async", return_value=0.0), \
             mock.patch("fastapi_sniper.is_consec_losses_paused", return_value=(False, 0.0)), \
             mock.patch("MetaTrader5.symbol_info_tick", return_value=None):

            # Happy path
            passed, reason = await fastapi_sniper.run_composite_preflight_checklist(
                symbol=symbol,
                direction="BUY",
                lot=0.1,
                conviction=0.85,
                vpin=0.2,
                wasserstein_state="TRENDING",
                xgb_p=0.82,
                ddqn_p=0.80,
                payload={"data_quality_flag": "PRISTINE"}
            )
            return passed, reason

    passed, reason = asyncio.run(run_test())
    assert passed is True
    assert reason == "Passed"


def test_run_composite_preflight_checklist_sizing_fail():
    import asyncio
    symbol = "EURUSD"

    async def run_test():
        with mock.patch("fastapi_sniper.calculate_structural_atr_d1", return_value=0.0020):
            # Sizing Point 1 Fail
            passed, reason = await fastapi_sniper.run_composite_preflight_checklist(
                symbol=symbol,
                direction="BUY",
                lot=0.0,
                conviction=0.85,
                vpin=0.2,
                wasserstein_state="TRENDING",
                xgb_p=0.82,
                ddqn_p=0.80
            )
            return passed, reason

    passed, reason = asyncio.run(run_test())
    assert passed is False
    assert "Point 1 Fail" in reason


def test_run_composite_preflight_checklist_with_hmm_state_alias():
    import asyncio
    symbol = "EURUSD"

    mock_acc = mock.Mock()
    mock_acc.equity = 10000.0
    mock_acc.balance = 10000.0

    mock_info = mock.Mock()
    mock_info.digits = 5
    mock_info.point = 0.00001
    mock_info.trade_tick_value = 1.0
    mock_info.trade_tick_size = 0.00001
    mock_info.volume_min = 0.01
    mock_info.volume_max = 100.0
    mock_info.swap_long = -0.5
    mock_info.swap_short = -0.5
    mock_info.trade_stops_level = 10
    mock_mt5.symbol_info.return_value = mock_info

    async def run_test():
        with mock.patch("fastapi_sniper.get_cached_account_info_async", return_value=mock_acc), \
             mock.patch("fastapi_sniper.calculate_structural_atr_d1", return_value=0.0020), \
             mock.patch("fastapi_sniper.get_structural_multiplier", return_value=6.0), \
             mock.patch("fastapi_sniper.is_in_jpy_blackout", return_value=False), \
             mock.patch("fastapi_sniper.is_in_metals_macro_blackout", return_value=False), \
             mock.patch("fastapi_sniper.is_wall5_macro_blackout", return_value=(False, "")), \
             mock.patch("fastapi_sniper.get_daily_drawdown_async", return_value=0.0), \
             mock.patch("fastapi_sniper.is_consec_losses_paused", return_value=(False, 0.0)), \
             mock.patch("MetaTrader5.symbol_info_tick", return_value=None):

            # Test keyword argument hmm_state instead of wasserstein_state
            passed, reason = await fastapi_sniper.run_composite_preflight_checklist(
                symbol=symbol,
                direction="BUY",
                lot=0.1,
                conviction=0.85,
                vpin=0.2,
                xgb_p=0.82,
                ddqn_p=0.80,
                hmm_state="TRENDING",
                payload={"data_quality_flag": "PRISTINE"}
            )
            return passed, reason

    passed, reason = asyncio.run(run_test())
    assert passed is True
    assert reason == "Passed"
