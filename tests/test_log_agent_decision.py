import os
import json
import builtins
import pytest
from unittest.mock import patch, mock_open
import log_agent_decision

def test_log_decision_happy_path_cleared(tmp_path):
    # Patch TRAILS_DIR to a temporary directory
    temp_trails_dir = tmp_path / "decision_trails"

    original_exists = os.path.exists
    def mock_exists(path):
        if "runtime_context.json" in str(path):
            return False
        return original_exists(path)

    with patch("log_agent_decision.TRAILS_DIR", str(temp_trails_dir)), \
         patch("log_agent_decision.os.path.exists", side_effect=mock_exists):

        agent = "test_agent"
        symbol = "EURUSD"
        direction = "BUY"
        conviction = 0.85

        filepath = log_agent_decision.log_decision(agent, symbol, direction, conviction)

        # Verify file is created and exists
        assert os.path.exists(filepath)
        assert os.path.dirname(filepath) == str(temp_trails_dir)

        # Verify filename structure
        filename = os.path.basename(filepath)
        assert filename.startswith(f"{agent}_{symbol}_")
        assert filename.endswith(".json")

        # Verify contents
        with open(filepath, "r") as f:
            data = json.load(f)

        assert data["agent"] == agent
        assert data["symbol"] == symbol
        assert data["target_direction"] == direction
        assert data["calculated_conviction"] == conviction
        assert "id" in data
        assert "timestamp_map" in data
        assert "unix" in data["timestamp_map"]
        assert "iso" in data["timestamp_map"]

        # Guardrail states (conviction > 0.82)
        assert data["guardrail_states"]["epistemic_gate_cleared"] is True
        assert data["guardrail_states"]["entropy_blocker_active"] is False
        assert data["guardrail_states"]["macro_veto"] is False

        # Default runtime_context
        assert data["runtime_context"]["active_regime"] == "UNKNOWN"
        assert data["runtime_context"]["volatility_multiplier"] == 1.0
        assert data["runtime_context"]["cross_asset_correlation_flag"] is False

        assert data["final_pnl_outcome"] is None
        assert data["processed_by_hermes"] is False

def test_log_decision_not_cleared(tmp_path):
    temp_trails_dir = tmp_path / "decision_trails"

    original_exists = os.path.exists
    def mock_exists(path):
        if "runtime_context.json" in str(path):
            return False
        return original_exists(path)

    with patch("log_agent_decision.TRAILS_DIR", str(temp_trails_dir)), \
         patch("log_agent_decision.os.path.exists", side_effect=mock_exists):

        agent = "test_agent"
        symbol = "GBPUSD"
        direction = "SELL"
        conviction = 0.80

        filepath = log_agent_decision.log_decision(agent, symbol, direction, conviction)

        with open(filepath, "r") as f:
            data = json.load(f)

        assert data["guardrail_states"]["epistemic_gate_cleared"] is False

def test_log_decision_with_valid_runtime_context(tmp_path):
    temp_trails_dir = tmp_path / "decision_trails"

    mock_context = {
        "regime": "BULLISH",
        "volatility_multiplier": 1.5,
        "cross_asset_correlation_flag": True
    }
    mock_context_json = json.dumps(mock_context)

    original_exists = os.path.exists
    def mock_exists(path):
        if "runtime_context.json" in str(path):
            return True
        return original_exists(path)

    original_open = builtins.open
    m_read = mock_open(read_data=mock_context_json)

    def custom_open(file, mode='r', *args, **kwargs):
        if "runtime_context.json" in str(file):
            return m_read(file, mode, *args, **kwargs)
        return original_open(file, mode, *args, **kwargs)

    with patch("log_agent_decision.TRAILS_DIR", str(temp_trails_dir)), \
         patch("log_agent_decision.os.path.exists", side_effect=mock_exists), \
         patch("builtins.open", side_effect=custom_open):

        filepath = log_agent_decision.log_decision("agent", "EURUSD", "BUY", 0.90)

        # Since it is a real file on disk, we can read it using the real open
        with original_open(filepath, "r") as f:
            data = json.load(f)

        assert data["runtime_context"]["active_regime"] == "BULLISH"
        assert data["runtime_context"]["volatility_multiplier"] == 1.5
        assert data["runtime_context"]["cross_asset_correlation_flag"] is True

def test_log_decision_with_malformed_runtime_context(tmp_path):
    temp_trails_dir = tmp_path / "decision_trails"

    invalid_context_json = "{invalid_json"

    original_exists = os.path.exists
    def mock_exists(path):
        if "runtime_context.json" in str(path):
            return True
        return original_exists(path)

    original_open = builtins.open
    m_read = mock_open(read_data=invalid_context_json)

    def custom_open(file, mode='r', *args, **kwargs):
        if "runtime_context.json" in str(file):
            return m_read(file, mode, *args, **kwargs)
        return original_open(file, mode, *args, **kwargs)

    with patch("log_agent_decision.TRAILS_DIR", str(temp_trails_dir)), \
         patch("log_agent_decision.os.path.exists", side_effect=mock_exists), \
         patch("builtins.open", side_effect=custom_open):

        filepath = log_agent_decision.log_decision("agent", "EURUSD", "BUY", 0.90)

        with original_open(filepath, "r") as f:
            data = json.load(f)

        # Defaults should be preserved because exception in loading is caught
        assert data["runtime_context"]["active_regime"] == "UNKNOWN"
        assert data["runtime_context"]["volatility_multiplier"] == 1.0
        assert data["runtime_context"]["cross_asset_correlation_flag"] is False

def test_log_decision_write_failure(tmp_path, capsys):
    temp_trails_dir = tmp_path / "decision_trails"

    original_open = builtins.open

    def custom_open(file, mode='r', *args, **kwargs):
        if "decision_trails" in str(file) and "w" in mode:
            raise IOError("Disk full or permission denied")
        return original_open(file, mode, *args, **kwargs)

    with patch("log_agent_decision.TRAILS_DIR", str(temp_trails_dir)), \
         patch("log_agent_decision.os.path.exists", return_value=False), \
         patch("builtins.open", side_effect=custom_open):

        filepath = log_agent_decision.log_decision("agent", "EURUSD", "BUY", 0.90)

        # Verify the warning print
        captured = capsys.readouterr()
        assert "[HARNESS] Failed to write decision log:" in captured.out
        # Function still returns filepath
        assert filepath is not None
