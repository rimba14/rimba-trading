import os
import sys
from unittest import mock
import pytest
from fastapi.testclient import TestClient

# Defensive mocking of heavy external modules in sys.modules
if "MetaTrader5" not in sys.modules:
    mock_mt5 = mock.Mock()
    mock_mt5.initialize.return_value = True
    mock_mt5.terminal_info.return_value = mock.Mock(connected=True, trade_allowed=True)
    mock_mt5.symbols_get.return_value = []
    mock_mt5.symbol_select.return_value = True
    sys.modules["MetaTrader5"] = mock_mt5
else:
    mock_mt5 = sys.modules["MetaTrader5"]

# Mock other potentially missing modules
if "agents" not in sys.modules:
    sys.modules["agents"] = mock.Mock()
if "agents.risk_agent" not in sys.modules:
    sys.modules["agents.risk_agent"] = mock.Mock()

@pytest.fixture(autouse=True)
def setup_env():
    # Set up environmental variables required for verification
    original_api_key = os.environ.get("SENTINEL_API_KEY")
    os.environ["SENTINEL_API_KEY"] = "test-binance-key"
    os.environ["BINANCE_API_KEY"] = "fake-api-key"
    os.environ["BINANCE_SECRET"] = "fake-secret"
    yield
    if original_api_key is not None:
        os.environ["SENTINEL_API_KEY"] = original_api_key
    else:
        os.environ.pop("SENTINEL_API_KEY", None)

@pytest.fixture
def client():
    # Lazy import of binance_sniper inside the fixture to avoid collection-phase import pollution
    from binance_sniper import app
    return TestClient(app, raise_server_exceptions=False)

@pytest.mark.asyncio
async def test_map_symbol():
    from binance_sniper import map_symbol
    assert map_symbol("BTCUSD") == "BTC/USDT:USDT"
    assert map_symbol("ETHUSD") == "ETH/USDT:USDT"

@pytest.mark.asyncio
@mock.patch("binance_sniper.get_exchange")
async def test_execute_trade_success(mock_get_exchange, client):
    # Mocking exchange methods
    mock_exchange = mock.AsyncMock()
    mock_exchange.markets = {"BTC/USDT:USDT": {"limits": {"amount": {"min": 0.001}}}}
    # These are synchronous helper methods in CCXT, so use synchronous Mock
    mock_exchange.market = mock.Mock(return_value={"limits": {"amount": {"min": 0.001}}})
    mock_exchange.price_to_precision = mock.Mock(return_value="48000.0")
    mock_exchange.amount_to_precision = mock.Mock(return_value="0.01")

    mock_exchange.fetch_ticker.return_value = {"ask": 50000.0, "bid": 49990.0, "last": 50000.0}
    mock_exchange.fetch_balance.return_value = {"USDT": {"free": 1000.0}}
    mock_exchange.create_order.return_value = {"id": "999888"}
    mock_get_exchange.return_value = mock_exchange

    # Mock fastapi_sniper functions to avoid MT5 calls during sizing/ATR calculation
    with mock.patch("binance_sniper.calculate_structural_atr_d1", return_value=1000.0) as mock_atr, \
         mock.patch("binance_sniper.get_structural_multiplier", return_value=4.0) as mock_mult:

        signal_payload = {
            "symbol": "BTCUSD",
            "direction": "BUY",
            "conviction": 0.85,
            "wasserstein_state": "TRENDING"
        }

        headers = {"X-API-Key": "test-binance-key"}
        response = client.post("/execute_trade", json=signal_payload, headers=headers)

        assert response.status_code == 200
        json_data = response.json()
        assert json_data["status"] == "success"
        assert json_data["main_order"] == "999888"
        mock_exchange.load_markets.assert_called_once()
        mock_exchange.create_order.assert_any_call("BTC/USDT:USDT", "market", "buy", 0.01)

@pytest.mark.asyncio
@mock.patch("binance_sniper.get_exchange")
async def test_execute_trade_symbol_not_tradeable(mock_get_exchange, client):
    mock_exchange = mock.AsyncMock()
    # Empty markets dictionary -> symbol is not tradeable
    mock_exchange.markets = {}
    mock_get_exchange.return_value = mock_exchange

    signal_payload = {
        "symbol": "BTCUSD",
        "direction": "BUY",
        "conviction": 0.85,
        "wasserstein_state": "TRENDING"
    }

    headers = {"X-API-Key": "test-binance-key"}
    response = client.post("/execute_trade", json=signal_payload, headers=headers)

    # Verify that it preserved our 400 status code from HTTPException instead of transforming it to 500
    assert response.status_code == 400
    assert "not tradeable on Binance Futures" in response.json()["detail"]

@pytest.mark.asyncio
@mock.patch("binance_sniper.get_exchange")
async def test_execute_trade_load_markets_exception(mock_get_exchange, client):
    mock_exchange = mock.AsyncMock()
    # Mocking exchange.load_markets to raise a general exception (network failure, etc)
    mock_exchange.load_markets.side_effect = Exception("Binance connection timed out")
    mock_get_exchange.return_value = mock_exchange

    signal_payload = {
        "symbol": "BTCUSD",
        "direction": "BUY",
        "conviction": 0.85,
        "wasserstein_state": "TRENDING"
    }

    headers = {"X-API-Key": "test-binance-key"}
    response = client.post("/execute_trade", json=signal_payload, headers=headers)

    # Verify that general exceptions are caught and returned as 500
    assert response.status_code == 500
    assert "Binance connection timed out" in response.json()["detail"]

@pytest.mark.asyncio
async def test_execute_trade_unauthorized(client):
    signal_payload = {
        "symbol": "BTCUSD",
        "direction": "BUY",
        "conviction": 0.85,
        "wasserstein_state": "TRENDING"
    }

    # Request without API Key or with invalid API Key
    response = client.post("/execute_trade", json=signal_payload, headers={"X-API-Key": "wrong-key"})
    assert response.status_code == 403
    assert "Invalid API Key" in response.json()["detail"]
