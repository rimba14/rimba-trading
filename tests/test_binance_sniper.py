import sys
from unittest import mock

# Mocking MetaTrader5 before importing binance_sniper (or fastapi_sniper dependencies)
mock_mt5 = mock.Mock()
sys.modules["MetaTrader5"] = mock_mt5

# Mock agents.risk_agent
mock_risk_agent = mock.Mock()
sys.modules["agents"] = mock.Mock()
sys.modules["agents.risk_agent"] = mock_risk_agent

# Now we can import map_symbol
from binance_sniper import map_symbol

def test_map_symbol():
    # Test typical cases
    assert map_symbol("BTCUSD") == "BTC/USDT:USDT"
    assert map_symbol("ETHUSD") == "ETH/USDT:USDT"
    assert map_symbol("XAUUSD") == "XAU/USDT:USDT"

    # Test edge cases where 'USD' is in different positions or missing
    assert map_symbol("EURUSD") == "EUR/USDT:USDT"
    assert map_symbol("USDJPY") == "JPY/USDT:USDT"
    assert map_symbol("USDT") == "T/USDT:USDT"
    assert map_symbol("SOL") == "SOL/USDT:USDT"
