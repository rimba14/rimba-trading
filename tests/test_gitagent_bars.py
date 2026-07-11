import sys
import time
from unittest import mock
import pytest
import pandas as pd

# Mocking MetaTrader5 before importing gitagent_bars
mock_mt5 = mock.Mock()
sys.modules["MetaTrader5"] = mock_mt5

import gitagent_bars

def test_information_bar_streamer_init_with_tick():
    # Setup mock tick
    mock_tick = mock.Mock()
    mock_tick.time = 1700000000
    mock_mt5.symbol_info_tick.return_value = mock_tick

    streamer = gitagent_bars.InformationBarStreamer(["EURUSD"])

    # Assert lookback is exactly 300 seconds (5 minutes) from the tick time
    assert "EURUSD" in streamer.last_timestamps
    assert streamer.last_timestamps["EURUSD"] == 1700000000 - 300

def test_information_bar_streamer_init_without_tick():
    # Setup mock tick to be None
    mock_mt5.symbol_info_tick.return_value = None

    now = int(time.time())
    streamer = gitagent_bars.InformationBarStreamer(["EURUSD"])

    # Assert lookback is approx 300 seconds from current time
    assert "EURUSD" in streamer.last_timestamps
    assert abs(streamer.last_timestamps["EURUSD"] - (now - 300)) <= 2

def test_stream_bars_generates_bar_on_threshold():
    mock_mt5.symbol_info_tick.return_value = None

    # Create streamer with a low threshold for easy triggering
    streamer = gitagent_bars.InformationBarStreamer(["EURUSD"], threshold=1000.0)

    # Mock copy_ticks_from to return some ticks
    # tick is a structured array row: (time, bid, ask, last, volume, time_msc, flags, volume_real)
    tick1 = [1700000100, 1.1000, 1.1001, 0.0, 1.0, 1700000100000, 0, 1.0] # dollar_value = 1.1000 * 1.0 = 1.10
    tick2 = [1700000200, 1.1000, 1.1001, 0.0, 1000.0, 1700000200000, 0, 1000.0] # dollar_value = 1.1000 * 1000 = 1100.00 -> triggers bar!

    mock_mt5.copy_ticks_from.side_effect = [
        [tick1, tick2],
        None # to break or wait
    ]

    # Let's run streamer.stream_bars() but we only want to get one bar and stop
    # to avoid the infinite loop
    iterator = streamer.stream_bars()

    # We patch time.sleep to raise a KeyboardInterrupt to exit the infinite loop when called
    with mock.patch("time.sleep", side_effect=KeyboardInterrupt):
        try:
            bar = next(iterator)
            assert bar["symbol"] == "EURUSD"
            assert bar["dollar_value"] >= 1000.0
            assert bar["open"] == 1.1000
            assert bar["high"] == 1.1000
            assert bar["low"] == 1.1000
            assert bar["close"] == 1.1000
            assert bar["tick_volume"] == 2
            assert bar["real_volume"] == 1001.0
        except KeyboardInterrupt:
            pytest.fail("Should have yielded a bar before raising KeyboardInterrupt")
