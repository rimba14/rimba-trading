import os
import sys
from unittest import mock
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

def test_map_symbol():
    from binance_sniper import map_symbol
    assert map_symbol("BTCUSD") == "BTC/USDT:USDT"
    assert map_symbol("ETHUSD") == "ETH/USDT:USDT"
    assert map_symbol("SOLUSD") == "SOL/USDT:USDT"

def test_verify_api_key():
    from binance_sniper import verify_api_key
    with mock.patch.dict("os.environ", {"SENTINEL_API_KEY": "testkey"}):
        # Header is missing
        with pytest.raises(HTTPException) as excinfo:
            verify_api_key(None)
        assert excinfo.value.status_code == 403
        assert "Forbidden" in excinfo.value.detail

        # Header is incorrect
        with pytest.raises(HTTPException) as excinfo:
            verify_api_key("wrongkey")
        assert excinfo.value.status_code == 403
        assert "Forbidden" in excinfo.value.detail

        # Header is correct
        verify_api_key("testkey")  # should not raise

@pytest.mark.asyncio
async def test_get_exchange_missing_credentials():
    from binance_sniper import get_exchange
    with mock.patch.dict("os.environ", {}, clear=True):
        with pytest.raises(HTTPException) as excinfo:
            await get_exchange()
        assert excinfo.value.status_code == 400
        assert "BINANCE_API_KEY and BINANCE_SECRET must be set" in excinfo.value.detail

def get_mock_exchange():
    mock_exchange = mock.MagicMock()
    mock_exchange.load_markets = mock.AsyncMock()
    mock_exchange.markets = {"BTC/USDT:USDT": {}}
    mock_exchange.market = mock.Mock(return_value={
        'limits': {
            'amount': {
                'min': 0.001
            }
        }
    })
    mock_exchange.fetch_ticker = mock.AsyncMock(return_value={
        'ask': 100000.0,
        'bid': 99990.0,
        'last': 99995.0
    })
    mock_exchange.price_to_precision = mock.Mock(side_effect=lambda sym, val: str(round(val, 2)))
    mock_exchange.amount_to_precision = mock.Mock(side_effect=lambda sym, val: str(round(val, 4)))
    mock_exchange.fetch_balance = mock.AsyncMock(return_value={
        'USDT': {
            'free': 10000.0
        }
    })
    mock_exchange.create_order = mock.AsyncMock()
    mock_exchange.close = mock.AsyncMock()
    return mock_exchange

@pytest.mark.asyncio
async def test_execute_trade_happy_path():
    from binance_sniper import app
    mock_exchange = get_mock_exchange()
    mock_exchange.create_order.side_effect = [
        {'id': 'main_order_111'},  # first call: market order
        {'id': 'sl_order_222'}     # second call: stop_market SL order
    ]

    with mock.patch("binance_sniper.get_exchange", return_value=mock_exchange), \
         mock.patch("binance_sniper.calculate_structural_atr_d1", return_value=150.0), \
         mock.patch("binance_sniper.get_structural_multiplier", return_value=1.5), \
         mock.patch.dict("os.environ", {"SENTINEL_API_KEY": "testkey"}):

         client = TestClient(app)
         payload = {
             "symbol": "BTCUSD",
             "direction": "BUY",
             "conviction": 0.80,
             "override_lot": 0.05
         }
         headers = {"X-API-Key": "testkey"}
         response = client.post("/execute_trade", json=payload, headers=headers)

         assert response.status_code == 200
         data = response.json()
         assert data["status"] == "success"
         assert data["main_order"] == "main_order_111"

         mock_exchange.load_markets.assert_called_once()
         assert mock_exchange.create_order.call_count == 2

         first_call_args = mock_exchange.create_order.call_args_list[0]
         assert first_call_args[0] == ("BTC/USDT:USDT", "market", "buy", 0.05)

         second_call_args = mock_exchange.create_order.call_args_list[1]
         assert second_call_args[0][0] == "BTC/USDT:USDT"
         assert second_call_args[0][1] == "stop_market"
         assert second_call_args[0][2] == "sell"
         assert second_call_args[0][3] == 0.05
         assert second_call_args[0][5]['closePosition'] is True
         assert isinstance(second_call_args[0][5]['stopPrice'], float)

         mock_exchange.close.assert_called_once()

@pytest.mark.asyncio
async def test_execute_trade_bracket_failure_path():
    from binance_sniper import app
    mock_exchange = get_mock_exchange()
    mock_exchange.create_order.side_effect = [
        {'id': 'main_order_111'},  # first call succeeds
        Exception("Binance simulated bracket attachment error")  # second call fails
    ]

    with mock.patch("binance_sniper.get_exchange", return_value=mock_exchange), \
         mock.patch("binance_sniper.calculate_structural_atr_d1", return_value=150.0), \
         mock.patch("binance_sniper.get_structural_multiplier", return_value=1.5), \
         mock.patch.dict("os.environ", {"SENTINEL_API_KEY": "testkey"}):

         client = TestClient(app)
         payload = {
             "symbol": "BTCUSD",
             "direction": "BUY",
             "conviction": 0.80,
             "override_lot": 0.05
         }
         headers = {"X-API-Key": "testkey"}
         response = client.post("/execute_trade", json=payload, headers=headers)

         # It should still succeed (200 OK) because bracket attachment failure is caught in try-except block
         assert response.status_code == 200
         data = response.json()
         assert data["status"] == "success"
         assert data["main_order"] == "main_order_111"

         assert mock_exchange.create_order.call_count == 2
         mock_exchange.close.assert_called_once()

@pytest.mark.asyncio
async def test_execute_trade_main_order_failure_path():
    from binance_sniper import app
    mock_exchange = get_mock_exchange()
    mock_exchange.create_order.side_effect = Exception("Binance simulated main order error")

    with mock.patch("binance_sniper.get_exchange", return_value=mock_exchange), \
         mock.patch("binance_sniper.calculate_structural_atr_d1", return_value=150.0), \
         mock.patch("binance_sniper.get_structural_multiplier", return_value=1.5), \
         mock.patch.dict("os.environ", {"SENTINEL_API_KEY": "testkey"}):

         client = TestClient(app)
         payload = {
             "symbol": "BTCUSD",
             "direction": "BUY",
             "conviction": 0.80,
             "override_lot": 0.05
         }
         headers = {"X-API-Key": "testkey"}
         response = client.post("/execute_trade", json=payload, headers=headers)

         # It should raise an HTTP 500 error because main order failure is caught by the outer block
         assert response.status_code == 500
         assert "Binance simulated main order error" in response.json()["detail"]

         mock_exchange.close.assert_called_once()

@pytest.mark.asyncio
async def test_execute_trade_native_atr_fallback():
    from binance_sniper import app
    mock_exchange = get_mock_exchange()
    mock_exchange.create_order.side_effect = [
        {'id': 'main_order_fallback'},
        {'id': 'sl_order_fallback'}
    ]

    # 15 ohlcv candles (timestamp, open, high, low, close, volume)
    # High is 105, Low is 95, Close is 102
    # Prev Close is 102, so TR = max(105-95, 105-102, 102-95) = 10
    simulated_candles = [[i * 86400, 100.0, 105.0, 95.0, 102.0, 100.0] for i in range(15)]
    mock_exchange.fetch_ohlcv = mock.AsyncMock(return_value=simulated_candles)

    with mock.patch("binance_sniper.get_exchange", return_value=mock_exchange), \
         mock.patch("binance_sniper.calculate_structural_atr_d1", return_value=None), \
         mock.patch("binance_sniper.get_structural_multiplier", return_value=1.5), \
         mock.patch.dict("os.environ", {"SENTINEL_API_KEY": "testkey"}):

         client = TestClient(app)
         payload = {
             "symbol": "BTCUSD",
             "direction": "BUY",
             "conviction": 0.80,
             "override_lot": 0.05
         }
         headers = {"X-API-Key": "testkey"}
         response = client.post("/execute_trade", json=payload, headers=headers)

         assert response.status_code == 200
         data = response.json()
         assert data["status"] == "success"
         assert data["main_order"] == "main_order_fallback"

         mock_exchange.fetch_ohlcv.assert_called_once_with("BTC/USDT:USDT", timeframe='1d', limit=15)
         mock_exchange.close.assert_called_once()

@pytest.mark.asyncio
async def test_execute_trade_native_atr_fallback_empty_ohlcv():
    from binance_sniper import app
    mock_exchange = get_mock_exchange()
    mock_exchange.create_order.side_effect = [
        {'id': 'main_order_fallback_5pct'},
        {'id': 'sl_order_fallback_5pct'}
    ]
    mock_exchange.fetch_ohlcv = mock.AsyncMock(return_value=[])  # Empty list to force 5% fallback

    with mock.patch("binance_sniper.get_exchange", return_value=mock_exchange), \
         mock.patch("binance_sniper.calculate_structural_atr_d1", return_value=None), \
         mock.patch("binance_sniper.get_structural_multiplier", return_value=1.5), \
         mock.patch.dict("os.environ", {"SENTINEL_API_KEY": "testkey"}):

         client = TestClient(app)
         payload = {
             "symbol": "BTCUSD",
             "direction": "BUY",
             "conviction": 0.80,
             "override_lot": 0.05
         }
         headers = {"X-API-Key": "testkey"}
         response = client.post("/execute_trade", json=payload, headers=headers)

         assert response.status_code == 200
         data = response.json()
         assert data["status"] == "success"
         assert data["main_order"] == "main_order_fallback_5pct"

         mock_exchange.fetch_ohlcv.assert_called_once()
         mock_exchange.close.assert_called_once()

@pytest.mark.asyncio
async def test_execute_trade_symbol_not_tradeable():
    from binance_sniper import app
    mock_exchange = get_mock_exchange()
    mock_exchange.markets = {}  # Empty markets

    with mock.patch("binance_sniper.get_exchange", return_value=mock_exchange), \
         mock.patch("binance_sniper.calculate_structural_atr_d1", return_value=150.0), \
         mock.patch("binance_sniper.get_structural_multiplier", return_value=1.5), \
         mock.patch.dict("os.environ", {"SENTINEL_API_KEY": "testkey"}):

         client = TestClient(app)
         payload = {
             "symbol": "INVALID_SYMBOL",
             "direction": "BUY",
             "conviction": 0.80,
             "override_lot": 0.05
         }
         headers = {"X-API-Key": "testkey"}
         response = client.post("/execute_trade", json=payload, headers=headers)

         assert response.status_code == 400
         assert "not tradeable" in response.json()["detail"]
         mock_exchange.close.assert_called_once()

@pytest.mark.asyncio
async def test_execute_trade_dynamic_risk_sizing_and_clamping():
    from binance_sniper import app
    mock_exchange = get_mock_exchange()
    mock_exchange.market = mock.Mock(return_value={
        'limits': {
            'amount': {
                'min': 0.01
            }
        }
    })
    # Tiny balance of 1.0 USDT
    mock_exchange.fetch_balance = mock.AsyncMock(return_value={
        'USDT': {
            'free': 1.0
        }
    })
    mock_exchange.create_order.side_effect = [
        {'id': 'main_clamped'},
        {'id': 'sl_clamped'}
    ]

    with mock.patch("binance_sniper.get_exchange", return_value=mock_exchange), \
         mock.patch("binance_sniper.calculate_structural_atr_d1", return_value=150.0), \
         mock.patch("binance_sniper.get_structural_multiplier", return_value=1.5), \
         mock.patch.dict("os.environ", {"SENTINEL_API_KEY": "testkey"}):

         client = TestClient(app)
         payload = {
             "symbol": "BTCUSD",
             "direction": "BUY",
             "conviction": 0.80,
             "override_lot": 0.0  # forces dynamic risk sizing
         }
         headers = {"X-API-Key": "testkey"}
         response = client.post("/execute_trade", json=payload, headers=headers)

         assert response.status_code == 200
         data = response.json()
         assert data["status"] == "success"
         assert data["main_order"] == "main_clamped"

         # Check that first order was executed with clamped amount 0.01
         first_call_args = mock_exchange.create_order.call_args_list[0]
         assert first_call_args[0][3] == 0.01
         mock_exchange.close.assert_called_once()
