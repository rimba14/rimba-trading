import sys
import os
import io
import contextlib
import runpy
from unittest.mock import MagicMock, patch
import pandas as pd
import pytest

def test_sre_pulse_execution():
    """
    Test the execution of sre_pulse.py script.
    Verifies:
    1. Instantiation and retrieval of correct collection ('oracle_cache') from ArcticDB.
    2. Correct identification of '_meta' symbols.
    3. Proper classification of gate status based on 'meta_conviction' scores (BLOCKED vs GATE BREACHED).
    4. Robust handling of error paths inside the read loop (catching and reporting the error, then continuing).
    """
    # Mocking ArcticDB components
    mock_arctic_instance = MagicMock()
    mock_library = MagicMock()

    # Return symbols, containing symbols that end with '_meta'
    mock_library.list_symbols.return_value = [
        "EURUSD_meta",
        "GBPUSD_meta",
        "FAIL_meta",
        "AUDUSD_meta",
        "NORMAL_BUT_SKIPPED_meta"  # Exceeding the 15 symbols limit if list was larger, but we only have 5 here.
    ]

    # Setup dataframes for the symbols
    # EURUSD_meta: conviction 0.50 -> BLOCKED (Hysteresis Deadzone) (0.40 <= p <= 0.60)
    df_blocked = pd.DataFrame([{"meta_conviction": 0.50, "hmm_state": "BULL"}])
    # GBPUSD_meta: conviction 0.75 -> GATE BREACHED
    df_breached = pd.DataFrame([{"meta_conviction": 0.75, "hmm_state": "BEAR"}])
    # AUDUSD_meta: conviction 0.30 -> GATE BREACHED
    df_after_fail = pd.DataFrame([{"meta_conviction": 0.30, "hmm_state": "SIDE"}])

    mock_read_blocked = MagicMock()
    mock_read_blocked.data = df_blocked

    mock_read_breached = MagicMock()
    mock_read_breached.data = df_breached

    mock_read_after = MagicMock()
    mock_read_after.data = df_after_fail

    def mock_read_side_effect(symbol):
        if symbol == "EURUSD_meta":
            return mock_read_blocked
        elif symbol == "GBPUSD_meta":
            return mock_read_breached
        elif symbol == "FAIL_meta":
            raise ValueError("Database corruption on FAIL_meta")
        elif symbol == "AUDUSD_meta":
            return mock_read_after
        elif symbol == "NORMAL_BUT_SKIPPED_meta":
            return mock_read_after
        raise KeyError(f"Unknown symbol mock request: {symbol}")

    mock_library.read.side_effect = mock_read_side_effect
    mock_arctic_instance.__getitem__.return_value = mock_library

    # Patch arcticdb.Arctic to return our mock instance
    with patch("arcticdb.Arctic", return_value=mock_arctic_instance) as mock_arctic_class:
        # Capture stdout
        f = io.StringIO()
        with contextlib.redirect_stdout(f):
            # Run the script via runpy
            runpy.run_path("sre_pulse.py")

        output = f.getvalue()

    # Verify mock interactions
    mock_arctic_class.assert_called_once_with("lmdb://C:/Sentinel_Project/data/arctic_cache")
    mock_arctic_instance.__getitem__.assert_called_once_with("oracle_cache")
    mock_library.list_symbols.assert_called_once()

    # Verify outputs
    assert "=== LIVE P SCORE & HMM REGIME CACHE ===" in output

    # 1. EURUSD: HMM: BULL, p: 0.5000, Gate: BLOCKED (Hysteresis Deadzone)
    assert "[EURUSD] HMM: BULL    | Blended P Score: 0.5000 | Gate: BLOCKED (Hysteresis Deadzone)" in output

    # 2. GBPUSD: HMM: BEAR, p: 0.7500, Gate: GATE BREACHED
    assert "[GBPUSD] HMM: BEAR    | Blended P Score: 0.7500 | Gate: GATE BREACHED" in output

    # 3. FAIL: Error handling verifying
    assert "[FAIL_meta] Read Error: Database corruption on FAIL_meta" in output

    # 4. AUDUSD: HMM: SIDE, p: 0.3000, Gate: GATE BREACHED (verifies that processing continues after the error)
    assert "[AUDUSD] HMM: SIDE    | Blended P Score: 0.3000 | Gate: GATE BREACHED" in output
