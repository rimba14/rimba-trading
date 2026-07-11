import sys
from unittest import mock
import numpy as np

# Mocking MetaTrader5 before importing fastapi_sniper
mock_mt5 = mock.Mock()
sys.modules["MetaTrader5"] = mock_mt5

# Mock agents.risk_agent
mock_risk_agent = mock.Mock()
sys.modules["agents"] = mock.Mock()
sys.modules["agents.risk_agent"] = mock_risk_agent

import fastapi_sniper

def test_calculate_atr_and_swing_optimized():
    # Setup dummy structured data returned from copy_rates_from_pos
    lookback = 10
    rates = np.zeros(lookback + 1, dtype=[('high', 'f8'), ('low', 'f8'), ('close', 'f8')])
    # Initialize values
    for i in range(lookback + 1):
        rates[i]['high'] = 100.0 + i
        rates[i]['low'] = 90.0 - i
        rates[i]['close'] = 95.0 + (i % 2)

    mock_mt5.copy_rates_from_pos.return_value = rates

    mock_tick = mock.Mock()
    mock_tick.ask = 101.5
    mock_tick.bid = 98.5
    mock_mt5.symbol_info_tick.return_value = mock_tick

    atr, dist = fastapi_sniper.calculate_atr_and_swing("EURUSD", "BUY", lookback=lookback)

    # Calculate expected TR using manual logic
    tr_expected = []
    high = rates['high']
    low = rates['low']
    close = rates['close']
    for i in range(lookback):
        h_l = high[i+1] - low[i+1]
        h_pc = abs(high[i+1] - close[i])
        l_pc = abs(low[i+1] - close[i])
        tr_expected.append(max(h_l, h_pc, l_pc))

    expected_atr = float(np.mean(tr_expected))
    assert np.isclose(atr, expected_atr)
    print("Optimization test passed successfully!")
