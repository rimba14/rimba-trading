import pandas as pd
from unittest.mock import MagicMock
import pytest
from sre_pulse import run_pulse

def test_run_pulse(capsys):
    """
    Test the happy path and error paths of run_pulse in sre_pulse.py.
    This verifies both conditional outputs ('BLOCKED (Hysteresis Deadzone)' vs 'GATE BREACHED')
    and error-handling (except block triggered on Exception).
    """
    mock_store = MagicMock()
    mock_lib = MagicMock()

    # Configure symbols list with a mix of symbols
    mock_lib.list_symbols.return_value = ["EURUSD_meta", "GBPUSD_meta", "BTCUSD_meta"]

    # Configure mock read return values and exceptions
    def mock_read_side_effect(symbol):
        if symbol == "EURUSD_meta":
            mock_res = MagicMock()
            # 0.50 triggers "BLOCKED (Hysteresis Deadzone)"
            mock_res.data = pd.DataFrame([{"meta_conviction": 0.50, "hmm_state": "1"}])
            return mock_res
        elif symbol == "GBPUSD_meta":
            mock_res = MagicMock()
            # 0.75 triggers "GATE BREACHED"
            mock_res.data = pd.DataFrame([{"meta_conviction": 0.75, "hmm_state": "2"}])
            return mock_res
        elif symbol == "BTCUSD_meta":
            # Raises an exception to test the error path!
            raise ValueError("Simulated database read failure")
        else:
            mock_res = MagicMock()
            mock_res.data = pd.DataFrame([{"meta_conviction": 0.30, "hmm_state": "0"}])
            return mock_res

    mock_lib.read.side_effect = mock_read_side_effect
    mock_store.__getitem__.return_value = mock_lib

    # Run the pulse with our mocked store
    run_pulse(mock_store)

    # Capture standard output
    captured = capsys.readouterr()
    stdout_lines = [line.strip() for line in captured.out.splitlines() if line.strip()]

    # Assert header is printed
    assert "=== LIVE P SCORE & HMM REGIME CACHE ===" in stdout_lines[0]

    # Assert EURUSD logic (Hysteresis Deadzone)
    eurusd_line = [line for line in stdout_lines if "EURUSD" in line and "HMM:" in line][0]
    assert "HMM: 1" in eurusd_line
    assert "Blended P Score: 0.5000" in eurusd_line
    assert "Gate: BLOCKED (Hysteresis Deadzone)" in eurusd_line

    # Assert GBPUSD logic (GATE BREACHED)
    gbpusd_line = [line for line in stdout_lines if "GBPUSD" in line and "HMM:" in line][0]
    assert "HMM: 2" in gbpusd_line
    assert "Blended P Score: 0.7500" in gbpusd_line
    assert "Gate: GATE BREACHED" in gbpusd_line

    # Assert BTCUSD error path logic is handled and printed
    btcusd_line = [line for line in stdout_lines if "BTCUSD_meta" in line and "Read Error" in line][0]
    assert "[BTCUSD_meta] Read Error: Simulated database read failure" in btcusd_line
