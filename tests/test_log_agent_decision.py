import os
import json
import pytest
from unittest.mock import patch
import log_agent_decision
from log_agent_decision import log_decision

class MockFile:
    def __init__(self, content):
        self.content = content
    def __enter__(self):
        return self
    def __exit__(self, exc_type, exc_val, exc_tb):
        pass
    def read(self, size=-1):
        return self.content

@pytest.fixture
def mock_trails_dir(tmp_path, monkeypatch):
    temp_dir = tmp_path / "decision_trails"
    monkeypatch.setattr("log_agent_decision.TRAILS_DIR", str(temp_dir))
    return temp_dir

def test_log_decision_no_context_file(mock_trails_dir):
    """
    Test that log_decision handles the case where runtime_context.json does not exist.
    """
    original_exists = os.path.exists

    def selective_exists(path):
        if "runtime_context.json" in str(path):
            return False
        return original_exists(path)

    with patch("os.path.exists", side_effect=selective_exists):
        filepath = log_decision("test_agent", "EURUSD", "BUY", 0.5)

        assert os.path.exists(filepath)
        with open(filepath, "r") as f:
            data = json.load(f)

        assert data["agent"] == "test_agent"
        assert data["symbol"] == "EURUSD"
        assert data["target_direction"] == "BUY"
        assert data["calculated_conviction"] == 0.5
        assert data["runtime_context"]["active_regime"] == "UNKNOWN"
        assert data["runtime_context"]["volatility_multiplier"] == 1.0
        assert data["runtime_context"]["cross_asset_correlation_flag"] is False
        assert data["guardrail_states"]["epistemic_gate_cleared"] is False

def test_log_decision_valid_context_file(mock_trails_dir):
    """
    Test log_decision when runtime_context.json is present and valid.
    """
    original_exists = os.path.exists
    original_open = open

    def selective_exists(path):
        if "runtime_context.json" in str(path):
            return True
        return original_exists(path)

    def selective_open(file, mode="r", *args, **kwargs):
        if "runtime_context.json" in str(file):
            context_data = {
                "regime": "TRENDING_BULL",
                "volatility_multiplier": 2.5,
                "cross_asset_correlation_flag": True
            }
            return MockFile(json.dumps(context_data))
        return original_open(file, mode, *args, **kwargs)

    with patch("os.path.exists", side_effect=selective_exists), \
         patch("builtins.open", side_effect=selective_open):

        filepath = log_decision("test_agent", "GBPUSD", "SELL", 0.9)

        assert os.path.exists(filepath)
        with open(filepath, "r") as f:
            data = json.load(f)

        assert data["agent"] == "test_agent"
        assert data["symbol"] == "GBPUSD"
        assert data["target_direction"] == "SELL"
        assert data["calculated_conviction"] == 0.9
        assert data["runtime_context"]["active_regime"] == "TRENDING_BULL"
        assert data["runtime_context"]["volatility_multiplier"] == 2.5
        assert data["runtime_context"]["cross_asset_correlation_flag"] is True
        assert data["guardrail_states"]["epistemic_gate_cleared"] is True

def test_log_decision_invalid_json_context(mock_trails_dir):
    """
    Test the error path where runtime_context.json exists but contains invalid JSON.
    The exception should be caught and default values used.
    """
    original_exists = os.path.exists
    original_open = open

    def selective_exists(path):
        if "runtime_context.json" in str(path):
            return True
        return original_exists(path)

    def selective_open(file, mode="r", *args, **kwargs):
        if "runtime_context.json" in str(file):
            return MockFile("{invalid_json_here:::")
        return original_open(file, mode, *args, **kwargs)

    with patch("os.path.exists", side_effect=selective_exists), \
         patch("builtins.open", side_effect=selective_open):

        filepath = log_decision("test_agent", "USDJPY", "BUY", 0.82)

        assert os.path.exists(filepath)
        with open(filepath, "r") as f:
            data = json.load(f)

        # Defaults should be preserved because exception in parsing was caught
        assert data["runtime_context"]["active_regime"] == "UNKNOWN"
        assert data["runtime_context"]["volatility_multiplier"] == 1.0
        assert data["runtime_context"]["cross_asset_correlation_flag"] is False
        assert data["guardrail_states"]["epistemic_gate_cleared"] is False  # boundary check: 0.82 is not strictly > 0.82

def test_log_decision_context_open_error(mock_trails_dir):
    """
    Test the error path where open() raises an OSError (e.g. Permission Denied) for runtime_context.json.
    """
    original_exists = os.path.exists
    original_open = open

    def selective_exists(path):
        if "runtime_context.json" in str(path):
            return True
        return original_exists(path)

    def selective_open(file, mode="r", *args, **kwargs):
        if "runtime_context.json" in str(file):
            raise OSError("Permission denied")
        return original_open(file, mode, *args, **kwargs)

    with patch("os.path.exists", side_effect=selective_exists), \
         patch("builtins.open", side_effect=selective_open):

        filepath = log_decision("test_agent", "AUDUSD", "SELL", 0.83)

        assert os.path.exists(filepath)
        with open(filepath, "r") as f:
            data = json.load(f)

        # Defaults should be used
        assert data["runtime_context"]["active_regime"] == "UNKNOWN"
        assert data["guardrail_states"]["epistemic_gate_cleared"] is True  # 0.83 > 0.82

def test_log_decision_write_failure(mock_trails_dir, capsys):
    """
    Test that log_decision handles file-writing failures gracefully.
    """
    original_open = open

    def selective_open(file, mode="r", *args, **kwargs):
        if "decision_trails" in str(file) and "w" in mode:
            raise OSError("Disk Full")
        return original_open(file, mode, *args, **kwargs)

    with patch("builtins.open", side_effect=selective_open):
        filepath = log_decision("test_agent", "USDCAD", "BUY", 0.6)

        # Function should still return the filepath and not raise exception
        assert filepath is not None

        # Verify the failure message was printed to console/stdout
        captured = capsys.readouterr()
        assert "[HARNESS] Failed to write decision log:" in captured.out
        assert "Disk Full" in captured.out
