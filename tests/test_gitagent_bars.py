import pytest
from unittest.mock import MagicMock, patch
import time

def test_information_bar_streamer_lookback_with_tick():
    # Mock mt5.symbol_info_tick to return a valid tick object
    mock_tick = MagicMock()
    mock_tick.time = 1700000000

    with patch("MetaTrader5.symbol_info_tick", return_value=mock_tick):
        from gitagent_bars import InformationBarStreamer
        streamer = InformationBarStreamer(["EURUSD"])

        # Lookback must be exactly 300s (5m)
        assert streamer.last_timestamps["EURUSD"] == 1700000000 - 300

def test_information_bar_streamer_lookback_without_tick():
    # Mock mt5.symbol_info_tick to return None
    with patch("MetaTrader5.symbol_info_tick", return_value=None):
        from gitagent_bars import InformationBarStreamer

        current_time = 1700000000
        with patch("time.time", return_value=current_time):
            streamer = InformationBarStreamer(["EURUSD"])

            # Lookback must be exactly 300s (5m) using system time fallback
            assert streamer.last_timestamps["EURUSD"] == 1700000000 - 300
