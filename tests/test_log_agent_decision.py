import os
import json
import pytest
from unittest.mock import patch, mock_open
import log_agent_decision

# Save original functions to avoid recursion when patching
original_exists = os.path.exists
original_join = os.path.join

def test_log_decision_happy_path(tmp_path):
    # Mock TRAILS_DIR and config/runtime_context.json paths to isolate tests and avoid modifying real files
    mock_trails_dir = tmp_path / "data" / "decision_trails"

    def exists_side_effect(path):
        if "runtime_context.json" in path:
            return False
        return original_exists(path)

    with patch("log_agent_decision.TRAILS_DIR", str(mock_trails_dir)), \
         patch("log_agent_decision.os.path.exists", side_effect=exists_side_effect):

        # Run log_decision
        filepath = log_agent_decision.log_decision(
            agent="test_agent",
            symbol="EURUSD",
            target_direction="BUY",
            calculated_conviction=0.85
        )

        # Verify file creation and contents using the real os.path.exists
        assert original_exists(filepath)
        assert filepath.startswith(str(mock_trails_dir))

        with open(filepath, "r") as f:
            data = json.load(f)

        assert data["agent"] == "test_agent"
        assert data["symbol"] == "EURUSD"
        assert data["target_direction"] == "BUY"
        assert data["calculated_conviction"] == 0.85
        assert data["guardrail_states"]["epistemic_gate_cleared"] is True
        assert data["runtime_context"]["active_regime"] == "UNKNOWN"
        assert data["runtime_context"]["volatility_multiplier"] == 1.0
        assert data["runtime_context"]["cross_asset_correlation_flag"] is False

def test_log_decision_conviction_thresholds(tmp_path):
    mock_trails_dir = tmp_path / "data" / "decision_trails"

    def exists_side_effect(path):
        if "runtime_context.json" in path:
            return False
        return original_exists(path)

    with patch("log_agent_decision.TRAILS_DIR", str(mock_trails_dir)), \
         patch("log_agent_decision.os.path.exists", side_effect=exists_side_effect):

        # Test threshold boundaries
        # Case 1: conviction > 0.82
        fp1 = log_agent_decision.log_decision("agent1", "EURUSD", "BUY", 0.83)
        with open(fp1, "r") as f:
            d1 = json.load(f)
        assert d1["guardrail_states"]["epistemic_gate_cleared"] is True

        # Case 2: conviction == 0.82
        fp2 = log_agent_decision.log_decision("agent1", "EURUSD", "BUY", 0.82)
        with open(fp2, "r") as f:
            d2 = json.load(f)
        assert d2["guardrail_states"]["epistemic_gate_cleared"] is False

        # Case 3: conviction < 0.82
        fp3 = log_agent_decision.log_decision("agent1", "EURUSD", "BUY", 0.81)
        with open(fp3, "r") as f:
            d3 = json.load(f)
        assert d3["guardrail_states"]["epistemic_gate_cleared"] is False

def test_log_decision_with_real_temp_runtime_context(tmp_path):
    mock_trails_dir = tmp_path / "data" / "decision_trails"
    mock_context_file = tmp_path / "runtime_context.json"

    mock_context_data = {
        "regime": "BEARISH_REVERSAL",
        "volatility_multiplier": 2.2,
        "cross_asset_correlation_flag": True
    }

    with open(mock_context_file, "w") as f:
        json.dump(mock_context_data, f)

    with patch("log_agent_decision.TRAILS_DIR", str(mock_trails_dir)), \
         patch("log_agent_decision.os.path.join") as mock_join:

         def join_side_effect(*args):
             if "runtime_context.json" in args:
                 return str(mock_context_file)
             return original_join(*args)

         mock_join.side_effect = join_side_effect

         fp = log_agent_decision.log_decision("test_agent", "BTCUSD", "BUY", 0.9)

         assert original_exists(fp)
         with open(fp, "r") as f:
             data = json.load(f)

         assert data["runtime_context"]["active_regime"] == "BEARISH_REVERSAL"
         assert data["runtime_context"]["volatility_multiplier"] == 2.2
         assert data["runtime_context"]["cross_asset_correlation_flag"] is True

def test_log_decision_corrupt_runtime_context(tmp_path):
    mock_trails_dir = tmp_path / "data" / "decision_trails"
    mock_context_file = tmp_path / "runtime_context.json"

    with open(mock_context_file, "w") as f:
        f.write("{invalid_json:")

    with patch("log_agent_decision.TRAILS_DIR", str(mock_trails_dir)), \
         patch("log_agent_decision.os.path.join") as mock_join:

         def join_side_effect(*args):
             if "runtime_context.json" in args:
                 return str(mock_context_file)
             return original_join(*args)

         mock_join.side_effect = join_side_effect

         fp = log_agent_decision.log_decision("test_agent", "BTCUSD", "BUY", 0.9)

         assert original_exists(fp)
         with open(fp, "r") as f:
             data = json.load(f)

         # Should fallback gracefully to default values when JSON loading fails
         assert data["runtime_context"]["active_regime"] == "UNKNOWN"
         assert data["runtime_context"]["volatility_multiplier"] == 1.0
         assert data["runtime_context"]["cross_asset_correlation_flag"] is False

def test_log_decision_write_exception(tmp_path, capsys):
    mock_trails_dir = tmp_path / "data" / "decision_trails"

    def exists_side_effect(path):
        if "runtime_context.json" in path:
            return False
        return original_exists(path)

    with patch("log_agent_decision.TRAILS_DIR", str(mock_trails_dir)), \
         patch("log_agent_decision.os.path.exists", side_effect=exists_side_effect), \
         patch("builtins.open") as mock_open_builtin:

         # Mocking open on writing the file to raise an exception
         def open_side_effect(file, mode, *args, **kwargs):
             if "w" in mode:
                 raise IOError("Write failed")
             return original_exists.__globals__["__builtins__"]["open"](file, mode, *args, **kwargs)

         mock_open_builtin.side_effect = open_side_effect

         fp = log_agent_decision.log_decision("test_agent", "ETHUSD", "SELL", 0.7)

         captured = capsys.readouterr()
         assert "Failed to write decision log" in captured.out
