import os
import sys
import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from fastapi import HTTPException

# Mock MetaTrader5 before importing fastapi_sniper / binance_sniper
mock_mt5 = MagicMock()
sys.modules["MetaTrader5"] = mock_mt5
mock_mt5.initialize.return_value = True
mock_mt5.terminal_info.return_value = MagicMock(connected=True, trade_allowed=True)
mock_mt5.symbols_get.return_value = []
mock_mt5.symbol_select.return_value = True
mock_mt5.ORDER_TYPE_BUY = 0
mock_mt5.ORDER_TYPE_SELL = 1

# Mock other dependencies that might cause issues in the sandbox
sys.modules["sentinel_config"] = MagicMock()
sys.modules["capital_wall"] = MagicMock()
sys.modules["monitor_sentinel"] = MagicMock()

# Import verify_api_key, app, and other elements from binance_sniper
from binance_sniper import verify_api_key, app
from fastapi.testclient import TestClient

class MockAuthPassedException(Exception):
    pass

def test_verify_api_key_direct_correct():
    """Test directly calling verify_api_key when key matches SENTINEL_API_KEY."""
    with patch.dict(os.environ, {"SENTINEL_API_KEY": "valid_key"}):
        # Should not raise any exception
        verify_api_key("valid_key")

def test_verify_api_key_direct_incorrect():
    """Test directly calling verify_api_key when key doesn't match."""
    with patch.dict(os.environ, {"SENTINEL_API_KEY": "valid_key"}):
        with pytest.raises(HTTPException) as exc_info:
            verify_api_key("wrong_key")
        assert exc_info.value.status_code == 403
        assert exc_info.value.detail == "Forbidden: Invalid API Key"

def test_verify_api_key_direct_missing():
    """Test directly calling verify_api_key when no key is provided."""
    with patch.dict(os.environ, {"SENTINEL_API_KEY": "valid_key"}):
        with pytest.raises(HTTPException) as exc_info:
            verify_api_key(None)
        assert exc_info.value.status_code == 403

def test_verify_api_key_not_set():
    """Test directly calling verify_api_key when SENTINEL_API_KEY is not set."""
    # Ensure SENTINEL_API_KEY is not present in environment
    with patch.dict(os.environ, {}):
        if "SENTINEL_API_KEY" in os.environ:
            del os.environ["SENTINEL_API_KEY"]
        # When SENTINEL_API_KEY is not set, any key or None should pass.
        verify_api_key("any_key")
        verify_api_key(None)

def test_integration_auth_success():
    """Test FastAPI TestClient /execute_trade endpoint with a valid api key."""
    client = TestClient(app)
    # Mock get_exchange and other async code inside execute_trade to avoid actual CCXT calls.
    # Note: verify_api_key is checked BEFORE execute_trade dependency returns/runs.
    # But to prevent the actual handler execution if verify passes, we can mock get_exchange.
    with patch("binance_sniper.get_exchange") as mock_get_exchange, \
         patch.dict(os.environ, {"SENTINEL_API_KEY": "secret_key"}):

        mock_get_exchange.side_effect = MockAuthPassedException("Auth verification passed, stopped at CCXT")

        payload = {
            "symbol": "BTCUSD",
            "direction": "BUY",
            "conviction": 0.8
        }
        headers = {"x-api-key": "secret_key"}

        # TestClient raises the internal exception to the test thread.
        # This is expected since get_exchange was reached.
        with pytest.raises(MockAuthPassedException):
            client.post("/execute_trade", json=payload, headers=headers)

def test_integration_auth_forbidden():
    """Test FastAPI TestClient /execute_trade endpoint with an invalid api key."""
    client = TestClient(app)
    with patch.dict(os.environ, {"SENTINEL_API_KEY": "secret_key"}):
        payload = {
            "symbol": "BTCUSD",
            "direction": "BUY",
            "conviction": 0.8
        }
        headers = {"x-api-key": "wrong_key"}
        response = client.post("/execute_trade", json=payload, headers=headers)

        assert response.status_code == 403
        assert "Invalid API Key" in response.json()["detail"]

def test_integration_auth_missing_header():
    """Test FastAPI TestClient /execute_trade endpoint with missing api key header."""
    client = TestClient(app)
    with patch.dict(os.environ, {"SENTINEL_API_KEY": "secret_key"}):
        payload = {
            "symbol": "BTCUSD",
            "direction": "BUY",
            "conviction": 0.8
        }
        response = client.post("/execute_trade", json=payload)

        assert response.status_code == 403
