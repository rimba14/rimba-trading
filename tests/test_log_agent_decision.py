import json
import os
import time
import pytest
from unittest.mock import MagicMock, patch
import builtins

from log_agent_decision import log_decision

@pytest.fixture
def clean_trails_dir(tmpdir, mocker):
    # Patch TRAILS_DIR in log_agent_decision to point to the temporary directory
    mocker.patch("log_agent_decision.TRAILS_DIR", str(tmpdir))
    return str(tmpdir)

def test_log_decision_happy_path_no_context(clean_trails_dir):
    # Test logging decision when no runtime_context exists
    original_exists = os.path.exists

    def mock_exists(path):
        if "runtime_context.json" in str(path):
            return False
        return original_exists(path)

    with patch("os.path.exists", side_effect=mock_exists):
        filepath = log_decision(
            agent="test_agent",
            symbol="BTCUSD",
            target_direction="BUY",
            calculated_conviction=0.85
        )

    assert os.path.exists(filepath)
    with open(filepath, "r") as f:
        payload = json.load(f)

    assert payload["agent"] == "test_agent"
    assert payload["symbol"] == "BTCUSD"
    assert payload["target_direction"] == "BUY"
    assert payload["calculated_conviction"] == 0.85
    assert payload["runtime_context"]["active_regime"] == "UNKNOWN"
    assert payload["runtime_context"]["volatility_multiplier"] == 1.0
    assert payload["runtime_context"]["cross_asset_correlation_flag"] is False
    assert payload["guardrail_states"]["epistemic_gate_cleared"] is True

def test_log_decision_low_conviction_gate_cleared(clean_trails_dir):
    # Test that epistemic_gate_cleared is False when conviction is <= 0.82
    original_exists = os.path.exists

    def mock_exists(path):
        if "runtime_context.json" in str(path):
            return False
        return original_exists(path)

    with patch("os.path.exists", side_effect=mock_exists):
        filepath = log_decision(
            agent="test_agent_low",
            symbol="EURUSD",
            target_direction="SELL",
            calculated_conviction=0.75
        )

    assert os.path.exists(filepath)
    with open(filepath, "r") as f:
        payload = json.load(f)

    assert payload["guardrail_states"]["epistemic_gate_cleared"] is False

def test_log_decision_with_context(clean_trails_dir):
    # Test logging decision when runtime_context.json exists and is valid
    original_exists = os.path.exists
    original_open = builtins.open

    def mock_exists(path):
        if "runtime_context.json" in str(path):
            return True
        return original_exists(path)

    def mock_open_fn(file, mode="r", *args, **kwargs):
        if "runtime_context.json" in str(file):
            from unittest.mock import mock_open
            m = mock_open(read_data='{"regime": "BULL_TREND", "volatility_multiplier": 2.5, "cross_asset_correlation_flag": true}')
            return m(file, mode, *args, **kwargs)
        return original_open(file, mode, *args, **kwargs)

    with patch("os.path.exists", side_effect=mock_exists), \
         patch("builtins.open", side_effect=mock_open_fn):
        filepath = log_decision(
            agent="test_agent_context",
            symbol="GBPUSD",
            target_direction="BUY",
            calculated_conviction=0.90
        )

    assert os.path.exists(filepath)
    with open(filepath, "r") as f:
        payload = json.load(f)

    assert payload["runtime_context"]["active_regime"] == "BULL_TREND"
    assert payload["runtime_context"]["volatility_multiplier"] == 2.5
    assert payload["runtime_context"]["cross_asset_correlation_flag"] is True

def test_log_decision_invalid_context_json(clean_trails_dir):
    # Test logging decision when runtime_context.json exists but is not valid JSON
    original_exists = os.path.exists
    original_open = builtins.open

    def mock_exists(path):
        if "runtime_context.json" in str(path):
            return True
        return original_exists(path)

    def mock_open_fn(file, mode="r", *args, **kwargs):
        if "runtime_context.json" in str(file):
            from unittest.mock import mock_open
            # Invalid JSON data
            m = mock_open(read_data='{invalid json}')
            return m(file, mode, *args, **kwargs)
        return original_open(file, mode, *args, **kwargs)

    with patch("os.path.exists", side_effect=mock_exists), \
         patch("builtins.open", side_effect=mock_open_fn):
        filepath = log_decision(
            agent="test_agent_invalid_json",
            symbol="EURUSD",
            target_direction="BUY",
            calculated_conviction=0.90
        )

    assert os.path.exists(filepath)
    with open(filepath, "r") as f:
        payload = json.load(f)

    # Should fall back to default values gracefully
    assert payload["runtime_context"]["active_regime"] == "UNKNOWN"
    assert payload["runtime_context"]["volatility_multiplier"] == 1.0
    assert payload["runtime_context"]["cross_asset_correlation_flag"] is False

def test_log_decision_error_path(clean_trails_dir, capsys):
    # Test the exception handling path during file write
    # We mock open to raise an IOError when opening a trail file for writing
    original_open = builtins.open

    def mock_open_fn(file, mode="r", *args, **kwargs):
        if clean_trails_dir in str(file) and mode == "w":
            raise IOError("Simulated write failure")
        return original_open(file, mode, *args, **kwargs)

    with patch("builtins.open", side_effect=mock_open_fn):
        filepath = log_decision(
            agent="error_agent",
            symbol="XAUUSD",
            target_direction="BUY",
            calculated_conviction=0.95
        )

    # Verify that the file was not written (or doesn't exist)
    assert not os.path.exists(filepath)

    # Verify that filepath was still returned gracefully
    assert os.path.basename(filepath).startswith("error_agent_XAUUSD_")

    # Verify that warning was printed to stdout
    captured = capsys.readouterr()
    assert "[HARNESS] Failed to write decision log: Simulated write failure" in captured.out
