import sys
import os
from unittest import mock
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

# Mock MetaTrader5 and agents as necessary before importing binance_sniper
mock_mt5 = mock.Mock()
mock_mt5.initialize.return_value = True
mock_mt5.terminal_info.return_value = mock.Mock(connected=True, trade_allowed=True)
sys.modules["MetaTrader5"] = mock_mt5

mock_risk_agent = mock.Mock()
sys.modules["agents"] = mock.Mock()
sys.modules["agents.risk_agent"] = mock_risk_agent

# Now import binance_sniper and app
import binance_sniper
from binance_sniper import verify_api_key, app

@pytest.fixture
def client():
    # Set raise_server_exceptions=False so we can inspect custom HTTP exceptions
    # raised inside endpoints to verify key validation bypass/success.
    return TestClient(app, raise_server_exceptions=False)

def test_verify_api_key_no_expected_key():
    """If SENTINEL_API_KEY is not set, any or no key should pass."""
    with mock.patch.dict(os.environ, {}, clear=True):
        # Should not raise exception
        verify_api_key("anything")
        verify_api_key(None)

def test_verify_api_key_correct_key():
    """If SENTINEL_API_KEY is set, and correct key is provided, it should pass."""
    with mock.patch.dict(os.environ, {"SENTINEL_API_KEY": "secret_key"}):
        verify_api_key("secret_key")

def test_verify_api_key_incorrect_key():
    """If SENTINEL_API_KEY is set, but incorrect key is provided, raise 403 HTTPException."""
    with mock.patch.dict(os.environ, {"SENTINEL_API_KEY": "secret_key"}):
        with pytest.raises(HTTPException) as excinfo:
            verify_api_key("wrong_key")
        assert excinfo.value.status_code == 403
        assert "Forbidden" in excinfo.value.detail

def test_verify_api_key_missing_key():
    """If SENTINEL_API_KEY is set, but no key is provided, raise 403 HTTPException."""
    with mock.patch.dict(os.environ, {"SENTINEL_API_KEY": "secret_key"}):
        with pytest.raises(HTTPException) as excinfo:
            verify_api_key(None)
        assert excinfo.value.status_code == 403
        assert "Forbidden" in excinfo.value.detail

def test_endpoint_no_expected_key(client):
    """If SENTINEL_API_KEY is not set, requests to /execute_trade can proceed (even if they fail later)."""
    with mock.patch.dict(os.environ, {}, clear=True):
        # We mock map_symbol to raise a custom HTTPException so we know verify_api_key let it pass.
        with mock.patch("binance_sniper.map_symbol", side_effect=HTTPException(status_code=518, detail="Dependency Passed!")):
            payload = {
                "symbol": "BTCUSD",
                "direction": "BUY"
            }
            # Sending request with or without any key should bypass verification
            response = client.post("/execute_trade", json=payload, headers={"x-api-key": "random"})
            assert response.status_code == 518
            assert "Dependency Passed!" in response.json()["detail"]

def test_endpoint_with_correct_key(client):
    """If SENTINEL_API_KEY is set, request with correct key succeeds dependency verification."""
    with mock.patch.dict(os.environ, {"SENTINEL_API_KEY": "sentinel_test_secret"}):
        with mock.patch("binance_sniper.map_symbol", side_effect=HTTPException(status_code=518, detail="Dependency Passed!")):
            payload = {
                "symbol": "BTCUSD",
                "direction": "BUY"
            }
            response = client.post("/execute_trade", json=payload, headers={"x-api-key": "sentinel_test_secret"})
            assert response.status_code == 518
            assert "Dependency Passed!" in response.json()["detail"]

def test_endpoint_with_incorrect_key(client):
    """If SENTINEL_API_KEY is set, request with incorrect key gets 403 Forbidden."""
    with mock.patch.dict(os.environ, {"SENTINEL_API_KEY": "sentinel_test_secret"}):
        payload = {
            "symbol": "BTCUSD",
            "direction": "BUY"
        }
        response = client.post("/execute_trade", json=payload, headers={"x-api-key": "incorrect_secret"})
        assert response.status_code == 403
        assert "Forbidden: Invalid API Key" in response.json()["detail"]

def test_endpoint_with_missing_key(client):
    """If SENTINEL_API_KEY is set, request without header gets 403 Forbidden."""
    with mock.patch.dict(os.environ, {"SENTINEL_API_KEY": "sentinel_test_secret"}):
        payload = {
            "symbol": "BTCUSD",
            "direction": "BUY"
        }
        response = client.post("/execute_trade", json=payload)
        assert response.status_code == 403
        assert "Forbidden: Invalid API Key" in response.json()["detail"]
