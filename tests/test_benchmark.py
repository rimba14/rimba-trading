import pytest
from unittest.mock import patch, MagicMock
import benchmark
import requests

@pytest.fixture(autouse=True)
def reset_globals():
    original_prices = benchmark._LAST_CYCLE_PRICES.copy()
    original_atrs = benchmark._LAST_CYCLE_ATRs.copy()
    original_watchlist = benchmark.watchlist.copy()
    benchmark._LAST_CYCLE_PRICES = {}
    benchmark._LAST_CYCLE_ATRs = {}
    yield
    benchmark._LAST_CYCLE_PRICES = original_prices
    benchmark._LAST_CYCLE_ATRs = original_atrs
    benchmark.watchlist = original_watchlist

def test_fetch_benchmarks_success():
    url = "http://example.com/api"
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"key": "value"}

    with patch('requests.get', return_value=mock_response):
        result = benchmark.fetch_benchmarks(url)
        assert result == {"key": "value"}

def test_fetch_benchmarks_failure():
    url = "http://example.com/api"
    mock_response = MagicMock()
    mock_response.status_code = 404

    with patch('requests.get', return_value=mock_response):
        result = benchmark.fetch_benchmarks(url)
        assert result is None

def test_fetch_benchmarks_exception():
    url = "http://example.com/api"
    with patch('requests.get', side_effect=requests.exceptions.RequestException):
        result = benchmark.fetch_benchmarks(url)
        assert result is None

@patch('benchmark.mt5_symbol_info_tick')
@patch('benchmark._arctic_read')
def test_original_code(mock_arctic, mock_tick):
    # Mock tick
    tick = MagicMock()
    tick.bid = 10.0
    tick.ask = 11.0
    mock_tick.return_value = tick

    # Mock arctic
    meta = MagicMock()
    meta.data.iloc = [MagicMock()]
    meta.data.iloc[-1].get.return_value = 1.2
    mock_arctic.return_value = meta

    benchmark.watchlist = ["SYM1"]
    benchmark.original_code()

    assert benchmark._LAST_CYCLE_PRICES["SYM1"] == 10.5
    assert benchmark._LAST_CYCLE_ATRs["SYM1"] == 1.2

@patch('benchmark.mt5_symbol_info_tick')
@patch('benchmark._arctic_read')
def test_optimized_code(mock_arctic, mock_tick):
    # Mock tick
    tick = MagicMock()
    tick.bid = 20.0
    tick.ask = 21.0
    mock_tick.return_value = tick

    # Mock arctic
    meta = MagicMock()
    meta.data.iloc = [MagicMock()]
    meta.data.iloc[-1].get.return_value = 2.2
    mock_arctic.return_value = meta

    benchmark.watchlist = ["SYM1", "SYM2"]
    benchmark.optimized_code()

    assert benchmark._LAST_CYCLE_PRICES["SYM1"] == 20.5
    assert benchmark._LAST_CYCLE_ATRs["SYM1"] == 2.2
    assert benchmark._LAST_CYCLE_PRICES["SYM2"] == 20.5
    assert benchmark._LAST_CYCLE_ATRs["SYM2"] == 2.2

@patch('benchmark.mt5_symbol_info_tick')
def test_original_code_exception_handling(mock_tick):
    mock_tick.side_effect = Exception("MT5 error")
    benchmark.watchlist = ["SYM1"]
    # Should not raise exception because of try-except pass
    benchmark.original_code()
    assert "SYM1" not in benchmark._LAST_CYCLE_PRICES

@patch('benchmark.mt5_symbol_info_tick')
def test_optimized_code_exception_handling(mock_tick):
    mock_tick.side_effect = Exception("MT5 error")
    benchmark.watchlist = ["SYM1"]
    # Should not raise exception
    benchmark.optimized_code()
    assert "SYM1" not in benchmark._LAST_CYCLE_PRICES
