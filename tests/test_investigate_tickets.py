import sys
from unittest.mock import MagicMock, patch
import pytest
from collections import namedtuple

# Mock MetaTrader5 module
mt5_mock = MagicMock()
sys.modules['MetaTrader5'] = mt5_mock

import scratch.investigate_tickets as investigate_tickets

@pytest.fixture(autouse=True)
def reset_mocks():
    mt5_mock.reset_mock()

def test_investigate_init_failed(capsys):
    mt5_mock.initialize.return_value = False

    investigate_tickets.investigate()

    captured = capsys.readouterr()
    assert "MT5 Init Failed" in captured.out
    mt5_mock.initialize.assert_called_once()
    mt5_mock.history_deals_get.assert_not_called()

def test_investigate_deals_none_api_error(capsys):
    mt5_mock.initialize.return_value = True
    mt5_mock.history_deals_get.return_value = None
    mt5_mock.last_error.return_value = (-1, "Terminal terminal not connected")

    investigate_tickets.investigate()

    captured = capsys.readouterr()
    assert "Failed to fetch deals. MT5 Error Code: (-1, 'Terminal terminal not connected')" in captured.out
    mt5_mock.initialize.assert_called_once()
    mt5_mock.history_deals_get.assert_called_once()
    mt5_mock.last_error.assert_called_once()
    mt5_mock.shutdown.assert_called_once()

def test_investigate_deals_empty_list(capsys):
    mt5_mock.initialize.return_value = True
    mt5_mock.history_deals_get.return_value = ()

    investigate_tickets.investigate()

    captured = capsys.readouterr()
    assert "No deals found in the specified interval." in captured.out
    mt5_mock.initialize.assert_called_once()
    mt5_mock.history_deals_get.assert_called_once()
    mt5_mock.last_error.assert_not_called()
    mt5_mock.shutdown.assert_called_once()

# Namedtuple mimicking MT5 named tuple
TradeDeal = namedtuple('TradeDeal', [
    'time', 'symbol', 'ticket', 'order', 'type', 'entry',
    'price', 'volume', 'profit', 'comment', 'position_id'
])

def test_investigate_deals_match_and_no_match(capsys):
    mt5_mock.initialize.return_value = True

    # Create matching deal using namedtuple
    deal1 = TradeDeal(
        time=1600000000,
        symbol="EURUSD",
        ticket=1286047526,
        order=222222,
        type=0,
        entry=0,
        price=1.1200,
        volume=0.1,
        profit=10.0,
        comment="test",
        position_id=1286047526
    )

    mt5_mock.history_deals_get.return_value = (deal1,)

    investigate_tickets.investigate()

    captured = capsys.readouterr()
    assert "Matches for 1286047526 in Deals" in captured.out
    assert "No MT5 deals match 1286047548 in the last 7 days." in captured.out
    mt5_mock.initialize.assert_called_once()
    mt5_mock.history_deals_get.assert_called_once()
    mt5_mock.last_error.assert_not_called()
    mt5_mock.shutdown.assert_called_once()
