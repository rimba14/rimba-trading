import os
import pytest
from unittest.mock import MagicMock, patch
import sys
from fastapi import HTTPException

# Mock dependencies before importing binance_sniper
sys.modules["MetaTrader5"] = MagicMock()
sys.modules["fastapi_sniper"] = MagicMock()
sys.modules["ccxt"] = MagicMock()
sys.modules["ccxt.async_support"] = MagicMock()

from binance_sniper import verify_api_key

def test_verify_api_key_valid():
    with patch.dict(os.environ, {"SENTINEL_API_KEY": "test-key"}):
        # Should not raise any exception
        verify_api_key(x_api_key="test-key")

def test_verify_api_key_invalid():
    with patch.dict(os.environ, {"SENTINEL_API_KEY": "test-key"}):
        with pytest.raises(HTTPException) as excinfo:
            verify_api_key(x_api_key="wrong-key")
        assert excinfo.value.status_code == 403
        assert excinfo.value.detail == "Forbidden: Invalid API Key"

def test_verify_api_key_missing():
    with patch.dict(os.environ, {"SENTINEL_API_KEY": "test-key"}):
        with pytest.raises(HTTPException) as excinfo:
            verify_api_key(x_api_key=None)
        assert excinfo.value.status_code == 403

def test_verify_api_key_unsecured_mode():
    # When SENTINEL_API_KEY is not set in env
    with patch.dict(os.environ, {}, clear=True):
        if "SENTINEL_API_KEY" in os.environ:
             del os.environ["SENTINEL_API_KEY"]
        # Should not raise any exception regardless of what is passed
        verify_api_key(x_api_key="any-key")
        verify_api_key(x_api_key=None)

# Integration test with TestClient
from fastapi.testclient import TestClient
from binance_sniper import app

client = TestClient(app)

def test_app_auth_success():
    with patch.dict(os.environ, {"SENTINEL_API_KEY": "test-key"}):
        # We need to mock execute_trade's internal dependencies if we want to reach it
        # but here we just want to see if it passes verify_api_key
        with patch("binance_sniper.execute_trade", return_value={"status": "success"}):
             # We use a dummy symbol that will probably fail later but we check 403
             response = client.post("/execute_trade",
                                    json={"symbol": "BTCUSD", "direction": "BUY"},
                                    headers={"X-API-Key": "test-key"})
             assert response.status_code != 403

def test_app_auth_forbidden():
    with patch.dict(os.environ, {"SENTINEL_API_KEY": "test-key"}):
        response = client.post("/execute_trade",
                                json={"symbol": "BTCUSD", "direction": "BUY"},
                                headers={"X-API-Key": "wrong-key"})
        assert response.status_code == 403
