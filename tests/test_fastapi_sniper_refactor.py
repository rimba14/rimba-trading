
import sys
import asyncio
from unittest import mock
from dataclasses import dataclass

# Mocking MetaTrader5 and other dependencies before importing fastapi_sniper
mock_mt5 = mock.Mock()
sys.modules["MetaTrader5"] = mock_mt5
sys.modules["sentinel_config"] = mock.Mock()
sys.modules["sentinel_config"].WATCHLIST = []
sys.modules["sentinel_config"].KELLY_FRACTION = 1.0
sys.modules["sentinel_config"].PORTFOLIO_HEAT_CAP = 1.0
sys.modules["sentinel_config"].LEVERAGE_WALL = 10.0
sys.modules["sentinel_config"].STALENESS_THRESHOLD = 3600
sys.modules["sentinel_config"].EPISTEMIC_GATE = 0.8
sys.modules["sentinel_config"].MAGIC_NUMBER = 123456
sys.modules["sentinel_config"].HARD_RISK_CAP = 1.0
sys.modules["sentinel_config"].AC_LARGE_ORDER_THRESHOLD = 5.0

# Mock agents.risk_agent
mock_risk_agent = mock.Mock()
sys.modules["agents"] = mock.Mock()
sys.modules["agents.risk_agent"] = mock_risk_agent

# Mock other local modules
sys.modules["capital_wall"] = mock.Mock()
sys.modules["pre_execution_gate"] = mock.Mock()
sys.modules["tp_placement_engine"] = mock.Mock()
sys.modules["profit_manager_v28_34"] = mock.Mock()
sys.modules["arcticdb"] = mock.Mock()

import fastapi_sniper

import pytest

@pytest.mark.asyncio
async def test_calculate_institutional_levels():
    symbol = "EURUSD"
    direction = "BUY"
    price = 1.1000
    lot = 1.0
    conviction = 0.8

    mock_info = mock.Mock()
    mock_info.digits = 5
    mock_info.point = 0.00001
    mock_info.trade_stops_level = 10
    mock_info.trade_tick_value = 1.0
    mock_info.trade_tick_size = 0.00001
    mock_info.volume_step = 0.01
    mock_info.volume_min = 0.01
    mock_mt5.symbol_info.return_value = mock_info

    mock_acc = mock.Mock()
    mock_acc.balance = 10000.0

    with mock.patch("fastapi_sniper.calculate_structural_atr_d1", return_value=0.0020), \
         mock.patch("fastapi_sniper.get_structural_multiplier", return_value=6.0), \
         mock.patch("fastapi_sniper.get_cached_account_info_async", return_value=mock_acc):

        levels = await fastapi_sniper._calculate_institutional_levels(symbol, direction, price, lot, conviction, mock_info)

        assert levels.sl_dist >= 0.0020 * 6.0
        assert levels.sl_price < price
        assert levels.tp_price > price
        assert levels.adjusted_lot > 0
        assert levels.structural_atr == 0.0020

def test_get_strategy_metadata():
    conviction = 0.85
    alpha_features = {"timeframe": "M15", "strategy_type": "MEAN_REVERSION"}

    prefix, entry_tf, deal_comment = fastapi_sniper._get_strategy_metadata(conviction, alpha_features)

    assert "M15" in entry_tf
    assert "MR" in prefix
    assert "P0.85" in deal_comment

@pytest.mark.asyncio
async def test_apply_post_execution_stops():
    mock_pos = mock.Mock()
    mock_pos.symbol = "EURUSD"
    mock_pos.type = mock_mt5.ORDER_TYPE_BUY
    mock_pos.price_open = 1.1000
    mock_pos.ticket = 12345
    mock_pos.comment = "SENTINEL_v29.0_IRONCLAD_CADES"

    mock_info = mock.Mock()
    mock_info.trade_stops_level = 10
    mock_info.point = 0.00001
    mock_info.trade_tick_size = 0.00001
    mock_info.digits = 5
    mock_mt5.symbol_info.return_value = mock_info

    mock_tick = mock.Mock()
    mock_tick.bid = 1.0999
    mock_tick.ask = 1.1001
    mock_mt5.symbol_info_tick.return_value = mock_tick

    mock_mt5.history_deals_get.return_value = [mock.Mock(comment="SENTINEL_v29.0_IRONCLAD_CADES")]
    mock_mt5.positions_get.return_value = []

    with mock.patch("fastapi_sniper.get_timesfm_sl_distance", return_value=(0.0050, True)), \
         mock.patch("fastapi_sniper.atomic_sl_tp_modification", return_value=None) as mock_modify:

        success = await fastapi_sniper._apply_post_execution_stops(mock_pos, 0.8, 0.0, {}, 0.0020)

        assert success is True
        mock_modify.assert_called_once()
