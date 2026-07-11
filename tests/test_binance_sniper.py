import sys
from unittest import mock

# Mocking MetaTrader5 and other required modules before importing binance_sniper or fastapi_sniper
mock_mt5 = mock.Mock()
sys.modules["MetaTrader5"] = mock_mt5

mock_risk_agent = mock.Mock()
sys.modules["agents"] = mock.Mock()
sys.modules["agents.risk_agent"] = mock_risk_agent

from binance_sniper import map_symbol

def test_map_symbol_standard():
    assert map_symbol("BTCUSD") == "BTC/USDT:USDT"
    assert map_symbol("ETHUSD") == "ETH/USDT:USDT"
    assert map_symbol("SOLUSD") == "SOL/USDT:USDT"

def test_map_symbol_no_usd():
    # If the symbol doesn't have "USD"
    assert map_symbol("BNB") == "BNB/USDT:USDT"
    assert map_symbol("DOGE") == "DOGE/USDT:USDT"

def test_map_symbol_empty():
    assert map_symbol("") == "/USDT:USDT"

def test_map_symbol_lowercase_or_mixed():
    # Because .replace() is case-sensitive, "usd" won't be replaced
    assert map_symbol("btcusd") == "btcusd/USDT:USDT"
    assert map_symbol("BTCusd") == "BTCusd/USDT:USDT"
