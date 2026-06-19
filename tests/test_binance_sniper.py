import pytest
from binance_sniper import map_symbol

def test_map_symbol_standard():
    """Test standard transformation from BTCUSD to BTC/USDT:USDT"""
    assert map_symbol("BTCUSD") == "BTC/USDT:USDT"
    assert map_symbol("ETHUSD") == "ETH/USDT:USDT"
    assert map_symbol("SOLUSD") == "SOL/USDT:USDT"

def test_map_symbol_no_usd_suffix():
    """Test transformation when USD suffix is missing"""
    # Current implementation: "BTC" -> "BTC/USDT:USDT"
    assert map_symbol("BTC") == "BTC/USDT:USDT"

def test_map_symbol_lowercase():
    """Test behavior with lowercase input"""
    # Current implementation is case-sensitive for the replacement
    # "btcusd".replace("USD", "") -> "btcusd"
    assert map_symbol("btcusd") == "btcusd/USDT:USDT"

def test_map_symbol_multiple_usd():
    """Test behavior with multiple USD occurrences"""
    # Current implementation replaces all "USD" occurrences
    # "USDCUSD" -> "C"
    assert map_symbol("USDCUSD") == "C/USDT:USDT"

def test_map_symbol_empty():
    """Test behavior with empty string"""
    assert map_symbol("") == "/USDT:USDT"
