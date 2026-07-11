import sys
from unittest import mock

# Mocking MetaTrader5 before importing anything that might import it
mock_mt5 = mock.Mock()
sys.modules["MetaTrader5"] = mock_mt5

# Mock agents.risk_agent
mock_risk_agent = mock.Mock()
sys.modules["agents"] = mock.Mock()
sys.modules["agents.risk_agent"] = mock_risk_agent

from binance_sniper import map_symbol

def test_map_symbol_standard():
    assert map_symbol("BTCUSD") == "BTC/USDT:USDT"
    assert map_symbol("ETHUSD") == "ETH/USDT:USDT"
    assert map_symbol("SOLUSD") == "SOL/USDT:USDT"

def test_map_symbol_lowercase():
    # Since map_symbol uses oracle_sym.replace("USD", ""), we expect
    # lowercase usd to not be replaced unless we strictly match the case or it replaces "USD".
    # Let's verify what happens to "btcusd" vs "btcUSD"
    assert map_symbol("btcUSD") == "btc/USDT:USDT"
    assert map_symbol("btcusd") == "btcusd/USDT:USDT"

def test_map_symbol_no_usd():
    assert map_symbol("BTC") == "BTC/USDT:USDT"
    assert map_symbol("ETH") == "ETH/USDT:USDT"

def test_map_symbol_empty():
    assert map_symbol("") == "/USDT:USDT"
