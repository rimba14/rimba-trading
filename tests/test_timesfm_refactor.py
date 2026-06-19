
import sys
from unittest import mock
import pytest
import pandas as pd
from datetime import datetime, timezone, timedelta

# Mock dependencies before importing fastapi_sniper
mock_mt5 = mock.MagicMock()
sys.modules["MetaTrader5"] = mock_mt5
sys.modules["arcticdb"] = mock.MagicMock()

# Mock other potentially problematic imports if necessary
sys.modules["sentinel_config"] = mock.MagicMock()
sys.modules["monitor_sentinel"] = mock.MagicMock()
sys.modules["capital_wall"] = mock.MagicMock()

import fastapi_sniper

@pytest.fixture
def mock_oracle_lib():
    with mock.patch("fastapi_sniper._get_oracle_lib") as m:
        lib = mock.MagicMock()
        m.return_value = lib
        yield lib

def test_get_timesfm_sl_distance_valid_buy(mock_oracle_lib):
    symbol = "EURUSD"
    # p10 = 1.0900, p90 = 1.1100
    # direction = BUY, entry = 1.1000 (valid >= p10)
    # current_atr = 0.0020
    # structural_multiplier for EURUSD = 6.0 -> 0.0120

    timestamp = datetime.now(timezone.utc).timestamp()
    df = pd.DataFrame([{"p10": 1.0900, "p90": 1.1100, "timestamp": timestamp}])
    item = mock.MagicMock()
    item.data = df
    mock_oracle_lib.has_symbol.return_value = True
    mock_oracle_lib.read.return_value = item

    with mock.patch("fastapi_sniper.get_structural_multiplier", return_value=6.0):
        dist, valid = fastapi_sniper.get_timesfm_sl_distance(symbol, "BUY", 1.1000, 0.0020)

    # raw_dist = abs(1.1000 - 1.0900) = 0.0100
    # floor = 0.0020 * 6.0 = 0.0120
    # final_dist = max(0.0100, 0.0120) = 0.0120
    assert valid is True
    assert dist == pytest.approx(0.0120)

def test_get_timesfm_sl_distance_stale(mock_oracle_lib):
    symbol = "EURUSD"
    # Older than 4 hours
    timestamp = (datetime.now(timezone.utc) - timedelta(hours=5)).timestamp()
    df = pd.DataFrame([{"p10": 1.0900, "p90": 1.1100, "timestamp": timestamp}])
    item = mock.MagicMock()
    item.data = df
    mock_oracle_lib.has_symbol.return_value = True
    mock_oracle_lib.read.return_value = item

    with mock.patch("fastapi_sniper.get_structural_multiplier", return_value=6.0):
        dist, valid = fastapi_sniper.get_timesfm_sl_distance(symbol, "BUY", 1.1000, 0.0020)

    assert valid is False
    assert dist == pytest.approx(0.0120)

def test_get_timesfm_sl_distance_boundary_breach(mock_oracle_lib):
    symbol = "EURUSD"
    # direction BUY, entry 1.0800 (BREACH < p10=1.0900)
    timestamp = datetime.now(timezone.utc).timestamp()
    df = pd.DataFrame([{"p10": 1.0900, "p90": 1.1100, "timestamp": timestamp}])
    item = mock.MagicMock()
    item.data = df
    mock_oracle_lib.has_symbol.return_value = True
    mock_oracle_lib.read.return_value = item

    with mock.patch("fastapi_sniper.get_structural_multiplier", return_value=6.0):
        dist, valid = fastapi_sniper.get_timesfm_sl_distance(symbol, "BUY", 1.0800, 0.0020)

    assert valid is False
    assert dist == pytest.approx(0.0120)

def test_get_timesfm_sl_distance_valid_sell(mock_oracle_lib):
    symbol = "EURUSD"
    # p10 = 1.0900, p90 = 1.1100
    # direction = SELL, entry = 1.1000 (valid <= p90)
    timestamp = datetime.now(timezone.utc).timestamp()
    df = pd.DataFrame([{"p10": 1.0900, "p90": 1.1100, "timestamp": timestamp}])
    item = mock.MagicMock()
    item.data = df
    mock_oracle_lib.has_symbol.return_value = True
    mock_oracle_lib.read.return_value = item

    with mock.patch("fastapi_sniper.get_structural_multiplier", return_value=6.0):
        dist, valid = fastapi_sniper.get_timesfm_sl_distance(symbol, "SELL", 1.1000, 0.0020)

    # raw_dist = abs(1.1100 - 1.1000) = 0.0100
    # floor = 0.0120
    assert valid is True
    assert dist == pytest.approx(0.0120)

def test_get_timesfm_sl_distance_compression_above_floor(mock_oracle_lib):
    symbol = "EURUSD"
    # p10 = 1.0500, p90 = 1.1500
    # direction = BUY, entry = 1.1000
    # raw_dist = abs(1.1000 - 1.0500) = 0.0500
    # floor = 0.0120
    timestamp = datetime.now(timezone.utc).timestamp()
    df = pd.DataFrame([{"p10": 1.0500, "p90": 1.1500, "timestamp": timestamp}])
    item = mock.MagicMock()
    item.data = df
    mock_oracle_lib.has_symbol.return_value = True
    mock_oracle_lib.read.return_value = item

    with mock.patch("fastapi_sniper.get_structural_multiplier", return_value=6.0):
        dist, valid = fastapi_sniper.get_timesfm_sl_distance(symbol, "BUY", 1.1000, 0.0020)

    assert valid is True
    assert dist == pytest.approx(0.0500)
