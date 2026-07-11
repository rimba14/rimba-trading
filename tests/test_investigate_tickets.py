import sys
from unittest import mock
import pytest
import pytz
from datetime import datetime
from collections import namedtuple

# Mock MetaTrader5 before importing scratch.investigate_tickets
mock_mt5 = mock.MagicMock()
sys.modules["MetaTrader5"] = mock_mt5

import scratch.investigate_tickets as it

# Define a named tuple to perfectly mimic MT5 TradeDeal objects
Deal = namedtuple('Deal', ['time', 'symbol', 'ticket', 'order', 'type', 'entry', 'price', 'volume', 'profit', 'comment', 'position_id'])

def test_investigate_datetime_timezone_aware(capsys):
    """Test that investigate passes timezone-aware UTC datetime objects to history_deals_get."""
    mock_mt5.reset_mock()
    mock_mt5.initialize.return_value = True

    dummy_deal = Deal(
        time=1718000000,
        symbol='EURUSD',
        ticket=1286047526,
        order=1286047526,
        type=0,
        entry=0,
        price=1.0800,
        volume=0.1,
        profit=15.0,
        comment='Test deal',
        position_id=1286047526
    )

    mock_mt5.history_deals_get.return_value = (dummy_deal,)

    it.investigate()

    # Assert mt5 functions were called
    mock_mt5.initialize.assert_called_once()
    mock_mt5.history_deals_get.assert_called_once()
    mock_mt5.shutdown.assert_called_once()

    # Extract arguments passed to history_deals_get
    args, kwargs = mock_mt5.history_deals_get.call_args
    assert len(args) == 2, f"Expected 2 positional arguments, got {len(args)}"
    from_date, to_date = args

    # Assert that datetimes are timezone-aware and set to Etc/UTC
    assert isinstance(from_date, datetime)
    assert isinstance(to_date, datetime)

    assert from_date.tzinfo is not None, "from_date must be timezone-aware"
    assert to_date.tzinfo is not None, "to_date must be timezone-aware"

    expected_tz = pytz.timezone("Etc/UTC")

    assert from_date.tzinfo.tzname(from_date) == expected_tz.tzname(from_date), f"Expected Etc/UTC, got {from_date.tzinfo}"
    assert to_date.tzinfo.tzname(to_date) == expected_tz.tzname(to_date), f"Expected Etc/UTC, got {to_date.tzinfo}"

    # Also verify mock deals are printed
    captured = capsys.readouterr()
    assert "Matches for 1286047526 in Deals" in captured.out

def test_investigate_empty_deals(capsys):
    """Test that investigate handles empty deals successfully without calling mt5.last_error()."""
    mock_mt5.reset_mock()
    mock_mt5.initialize.return_value = True
    mock_mt5.history_deals_get.return_value = () # Empty tuple

    it.investigate()

    mock_mt5.history_deals_get.assert_called_once()
    mock_mt5.last_error.assert_not_called()

    captured = capsys.readouterr()
    assert "No deals found in the specified range." in captured.out
    assert "Failed to fetch deals." not in captured.out

def test_investigate_failed_deals(capsys):
    """Test that investigate handles deals being None as a failure and retrieves mt5.last_error()."""
    mock_mt5.reset_mock()
    mock_mt5.initialize.return_value = True
    mock_mt5.history_deals_get.return_value = None
    mock_mt5.last_error.return_value = (1, "Some MT5 error")

    it.investigate()

    mock_mt5.history_deals_get.assert_called_once()
    mock_mt5.last_error.assert_called_once()

    captured = capsys.readouterr()
    assert "Failed to fetch deals. MT5 Error Code: (1, 'Some MT5 error')" in captured.out
