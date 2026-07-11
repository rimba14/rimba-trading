import os
import sys
import pytest
from unittest import mock
from fastapi import HTTPException
from fastapi.testclient import TestClient

# Mock MetaTrader5
if "MetaTrader5" in sys.modules:
    mock_mt5 = sys.modules["MetaTrader5"]
else:
    mock_mt5 = mock.Mock()
    sys.modules["MetaTrader5"] = mock_mt5

# Mock agents.risk_agent
if "agents" in sys.modules:
    mock_agents = sys.modules["agents"]
else:
    mock_agents = mock.Mock()
    sys.modules["agents"] = mock_agents

if "agents.risk_agent" in sys.modules:
    mock_risk_agent = sys.modules["agents.risk_agent"]
else:
    mock_risk_agent = mock.Mock()
    sys.modules["agents.risk_agent"] = mock_risk_agent

# Now we can import the application modules
import binance_sniper
from binance_sniper import app, map_symbol, verify_api_key, TradeSignal

# Create client
client = TestClient(app)

def test_map_symbol():
    assert map_symbol("BTCUSD") == "BTC/USDT:USDT"
    assert map_symbol("ETHUSD") == "ETH/USDT:USDT"
    assert map_symbol("SOLUSD") == "SOL/USDT:USDT"

def test_verify_api_key_no_key_set():
    with mock.patch.dict(os.environ, {}, clear=True):
        # If SENTINEL_API_KEY is not set in env, it should not raise HTTPException (verify_api_key allows it if not set)
        verify_api_key(None)
        verify_api_key("some-key")

def test_verify_api_key_valid_and_invalid():
    with mock.patch.dict(os.environ, {"SENTINEL_API_KEY": "secret123"}):
        # Correct key
        verify_api_key("secret123")

        # Missing key
        with pytest.raises(HTTPException) as exc_info:
            verify_api_key(None)
        assert exc_info.value.status_code == 403
        assert "Invalid API Key" in exc_info.value.detail

        # Incorrect key
        with pytest.raises(HTTPException) as exc_info:
            verify_api_key("wrong_key")
        assert exc_info.value.status_code == 403
        assert "Invalid API Key" in exc_info.value.detail


# Helper mock exchange
class MockExchange:
    def __init__(self):
        self.markets = ["BTC/USDT:USDT"]
        self.close_called = False

    async def load_markets(self):
        pass

    def market(self, symbol):
        return {
            'limits': {
                'amount': {
                    'min': 0.001,
                    'max': 1000.0
                }
            }
        }

    async def fetch_ticker(self, symbol):
        return {
            'ask': 100000.0,
            'bid': 99990.0,
            'last': 99995.0
        }

    def price_to_precision(self, symbol, price):
        return f"{price:.2f}"

    def amount_to_precision(self, symbol, amount):
        return f"{amount:.4f}"

    async def fetch_balance(self):
        return {
            'USDT': {
                'free': 10000.0,
                'total': 10000.0
            }
        }

    async def create_order(self, symbol, type_, side, amount, price=None, params=None):
        if type_ == 'market':
            return {'id': 'main_order_777'}
        elif type_ == 'stop_market':
            return {'id': 'sl_order_888'}
        raise Exception("Unsupported order type in MockExchange")

    async def close(self):
        self.close_called = True


@pytest.mark.asyncio
@mock.patch("binance_sniper.calculate_structural_atr_d1", return_value=2000.0)
@mock.patch("binance_sniper.get_structural_multiplier", return_value=4.0)
async def test_execute_trade_happy_path(mock_get_mult, mock_calc_atr):
    mock_exchange = MockExchange()

    with mock.patch("binance_sniper.get_exchange", return_value=mock_exchange), \
         mock.patch.dict(os.environ, {"SENTINEL_API_KEY": "secret123"}):

        payload = {
            "symbol": "BTCUSD",
            "direction": "BUY",
            "conviction": 0.80,
            "xgb_p": 0.5,
            "ddqn_p": 0.5,
            "wasserstein_state": "HIGH-VOL MEAN REVERSION",
            "timestamp": 123456789,
            "reasoning": "Test reasoning",
            "vpin": 0.0,
            "signal_type": "MOMENTUM",
            "rsi": 50.0,
            "data_quality_flag": "PRISTINE",
            "alpha_features": {},
            "vrs": 1.0,
            "applied_dynamic_gate": None,
            "strategy_type": "MOMENTUM",
            "sl": 0.0,
            "tp": 0.0,
            "size_multiplier": 1.0,
            "override_lot": 0.0,
            "tag": "test"
        }

        response = client.post("/execute_trade", json=payload, headers={"x-api-key": "secret123"})

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["main_order"] == "main_order_777"
        assert mock_exchange.close_called is True


@pytest.mark.asyncio
@mock.patch("binance_sniper.calculate_structural_atr_d1", return_value=2000.0)
@mock.patch("binance_sniper.get_structural_multiplier", return_value=4.0)
async def test_execute_trade_bracket_attachment_failure(mock_get_mult, mock_calc_atr):
    """
    Target test for line 163+ in binance_sniper.py
    Verifies that if creating the SL bracket order fails (throws an Exception),
    the error is caught, execution is NOT aborted, the main order ID is still returned,
    and exchange is closed.
    """
    mock_exchange = MockExchange()

    # Force the SL bracket creation to throw an Exception
    async def failing_create_order(symbol, type_, side, amount, price=None, params=None):
        if type_ == 'market':
            return {'id': 'main_order_777'}
        elif type_ == 'stop_market':
            raise Exception("Simulated Binance bracket attachment failure")
        raise Exception("Unsupported order type in MockExchange")

    mock_exchange.create_order = failing_create_order

    with mock.patch("binance_sniper.get_exchange", return_value=mock_exchange), \
         mock.patch.dict(os.environ, {"SENTINEL_API_KEY": "secret123"}):

        payload = {
            "symbol": "BTCUSD",
            "direction": "BUY",
            "conviction": 0.80,
            "xgb_p": 0.5,
            "ddqn_p": 0.5,
            "wasserstein_state": "HIGH-VOL MEAN REVERSION",
            "timestamp": 123456789,
            "reasoning": "Test reasoning",
            "vpin": 0.0,
            "signal_type": "MOMENTUM",
            "rsi": 50.0,
            "data_quality_flag": "PRISTINE",
            "alpha_features": {},
            "vrs": 1.0,
            "applied_dynamic_gate": None,
            "strategy_type": "MOMENTUM",
            "sl": 0.0,
            "tp": 0.0,
            "size_multiplier": 1.0,
            "override_lot": 0.0,
            "tag": "test"
        }

        response = client.post("/execute_trade", json=payload, headers={"x-api-key": "secret123"})

        # The HTTP execution should still succeed with 200 OK because the except Exception block handles the failure!
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["main_order"] == "main_order_777"
        assert mock_exchange.close_called is True


@pytest.mark.asyncio
@mock.patch("binance_sniper.calculate_structural_atr_d1", return_value=2000.0)
@mock.patch("binance_sniper.get_structural_multiplier", return_value=4.0)
async def test_execute_trade_global_failure(mock_get_mult, mock_calc_atr):
    """
    Verifies that if a global execution exception is thrown (e.g. balance fetch fails),
    it raises a 500 HTTPException and ensures the exchange is closed in the finally block.
    """
    mock_exchange = MockExchange()

    async def failing_fetch_balance():
        raise Exception("Binance API down")

    mock_exchange.fetch_balance = failing_fetch_balance

    with mock.patch("binance_sniper.get_exchange", return_value=mock_exchange), \
         mock.patch.dict(os.environ, {"SENTINEL_API_KEY": "secret123"}):

        payload = {
            "symbol": "BTCUSD",
            "direction": "BUY",
            "conviction": 0.80,
            "xgb_p": 0.5,
            "ddqn_p": 0.5,
            "wasserstein_state": "HIGH-VOL MEAN REVERSION",
            "timestamp": 123456789,
            "reasoning": "Test reasoning",
            "vpin": 0.0,
            "signal_type": "MOMENTUM",
            "rsi": 50.0,
            "data_quality_flag": "PRISTINE",
            "alpha_features": {},
            "vrs": 1.0,
            "applied_dynamic_gate": None,
            "strategy_type": "MOMENTUM",
            "sl": 0.0,
            "tp": 0.0,
            "size_multiplier": 1.0,
            "override_lot": 0.0,
            "tag": "test"
        }

        response = client.post("/execute_trade", json=payload, headers={"x-api-key": "secret123"})

        assert response.status_code == 500
        assert "Binance API down" in response.json()["detail"]
        assert mock_exchange.close_called is True
