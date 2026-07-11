import pytest
from unittest.mock import MagicMock, patch
import sys
import pandas as pd
import numpy as np

# Ensure MetaTrader5 is mocked in sys.modules
if "MetaTrader5" not in sys.modules:
    sys.modules["MetaTrader5"] = MagicMock()

import MetaTrader5 as mt5
from gitagent_bars import InformationBarStreamer

def test_zero_volume_broker_handling():
    # Configure mock
    mt5.symbol_info_tick = MagicMock(return_value=None)

    # 3 ticks with zero volume
    # format: (time, bid, ask, last, volume, time_msc, flags, volume_real)
    mock_ticks = [
        (1600000000, 100.0, 100.5, 0.0, 0.0, 1600000000100, 0, 0.0),
        (1600000001, 101.0, 101.5, 0.0, 0.0, 1600000000200, 0, 0.0),
        (1600000002, 102.0, 102.5, 0.0, 0.0, 1600000000300, 0, 0.0),
    ]

    mt5.copy_ticks_from = MagicMock(side_effect=[mock_ticks, None])

    # Instantiate streamer with low threshold to trigger bar on these ticks
    streamer = InformationBarStreamer(symbols=["EURUSD"], threshold=250.0)

    # Get generator
    gen = streamer.stream_bars()

    # Consume the first yielded bar
    bar = next(gen)

    # Verification
    assert bar is not None
    assert bar["symbol"] == "EURUSD"
    # Prices should be bid since last is 0.0
    assert bar["open"] == 100.0
    assert bar["high"] == 102.0
    assert bar["low"] == 100.0
    assert bar["close"] == 102.0

    # Real volume must be corrected and not be 0.0
    assert bar["real_volume"] > 0.0
    # Since each tick had 0.0 volume, but we corrected it to 1.0, sum of real_volume should be 3.0
    assert bar["real_volume"] == 3.0
