import os
import json
import pytest
from unittest.mock import patch, mock_open

# Import the module to be tested
import log_agent_decision

def test_log_decision_success(tmp_path):
    # Set TRAILS_DIR to a temporary directory to avoid cluttering local files
    temp_trails_dir = os.path.join(tmp_path, "decision_trails")

    with patch("log_agent_decision.TRAILS_DIR", temp_trails_dir):
        agent = "test_agent"
        symbol = "EURUSD"
        direction = "BUY"
        conviction = 0.85

        # Run log_decision
        filepath = log_agent_decision.log_decision(agent, symbol, direction, conviction)

        # Check that the returned filepath starts with our temporary trails dir
        assert filepath.startswith(temp_trails_dir)

        # Verify the file actually exists and contains correct JSON contents
        assert os.path.exists(filepath)
        with open(filepath, "r") as f:
            data = json.load(f)

        # Verify content matches what is expected
        assert data["agent"] == agent
        assert data["symbol"] == symbol
        assert data["target_direction"] == direction
        assert data["calculated_conviction"] == conviction
        assert data["guardrail_states"]["epistemic_gate_cleared"] is True
        assert data["guardrail_states"]["entropy_blocker_active"] is False
        assert data["guardrail_states"]["macro_veto"] is False
        assert data["final_pnl_outcome"] is None
        assert data["processed_by_hermes"] is False
        assert "timestamp_map" in data
        assert "unix" in data["timestamp_map"]
        assert "iso" in data["timestamp_map"]


def test_log_decision_success_gate_cleared_false(tmp_path):
    # Set TRAILS_DIR to a temporary directory
    temp_trails_dir = os.path.join(tmp_path, "decision_trails")

    with patch("log_agent_decision.TRAILS_DIR", temp_trails_dir):
        # When conviction <= 0.82, epistemic_gate_cleared should be False
        filepath = log_agent_decision.log_decision("test_agent", "EURUSD", "BUY", 0.80)

        assert os.path.exists(filepath)
        with open(filepath, "r") as f:
            data = json.load(f)

        assert data["guardrail_states"]["epistemic_gate_cleared"] is False


def test_log_decision_write_failure(tmp_path, capsys):
    # Set TRAILS_DIR to a temporary directory
    temp_trails_dir = os.path.join(tmp_path, "decision_trails")

    with patch("log_agent_decision.TRAILS_DIR", temp_trails_dir):
        # We patch builtins.open to raise an exception when attempting to write ("w" mode)
        # We allow other modes (like "r" or read-only) just in case, but raise an exception for "w"
        original_open = open

        def mock_open_with_error(file, mode="r", *args, **kwargs):
            if "w" in mode:
                raise OSError("Simulated write failure")
            return original_open(file, mode, *args, **kwargs)

        with patch("builtins.open", side_effect=mock_open_with_error):
            agent = "test_agent"
            symbol = "EURUSD"
            direction = "BUY"
            conviction = 0.85

            # Call log_decision which will hit the write error
            filepath = log_agent_decision.log_decision(agent, symbol, direction, conviction)

            # Assert that the filepath is still returned
            assert filepath.startswith(temp_trails_dir)

            # Capture printed outputs
            captured = capsys.readouterr()

            # Verify the exception was caught and the appropriate log was printed
            assert "[HARNESS] Failed to write decision log: Simulated write failure" in captured.out

            # Verify the file does not exist (since writing failed)
            assert not os.path.exists(filepath)
