import os
import json
import uuid
import pytest
from unittest.mock import patch

import log_agent_decision
from log_agent_decision import log_decision

def test_log_decision_happy_path(tmp_path):
    """Test happy path with default values when config/runtime_context.json does not exist."""
    temp_trails_dir = tmp_path / "data" / "decision_trails"
    dummy_file = tmp_path / "log_agent_decision.py"

    with patch("log_agent_decision.TRAILS_DIR", str(temp_trails_dir)), \
         patch("log_agent_decision.__file__", str(dummy_file)):

        agent = "test_agent"
        symbol = "EURUSD"
        target_direction = "BUY"
        calculated_conviction = 0.85

        filepath = log_decision(agent, symbol, target_direction, calculated_conviction)

        # Verify file is created in temp directory
        assert os.path.exists(filepath)
        assert str(temp_trails_dir) in filepath

        # Verify JSON content
        with open(filepath, "r") as f:
            data = json.load(f)

        assert "id" in data
        assert uuid.UUID(data["id"]) # Valid UUID format
        assert data["agent"] == agent
        assert data["symbol"] == symbol
        assert data["target_direction"] == target_direction
        assert data["calculated_conviction"] == calculated_conviction
        assert "timestamp_map" in data
        assert "unix" in data["timestamp_map"]
        assert "iso" in data["timestamp_map"]

        # Check runtime context default values when config doesn't exist
        assert data["runtime_context"]["active_regime"] == "UNKNOWN"
        assert data["runtime_context"]["volatility_multiplier"] == 1.0
        assert data["runtime_context"]["cross_asset_correlation_flag"] is False

        # Check guardrail states
        assert "guardrail_states" in data
        assert data["guardrail_states"]["epistemic_gate_cleared"] is True
        assert data["guardrail_states"]["entropy_blocker_active"] is False
        assert data["guardrail_states"]["macro_veto"] is False

        assert data["final_pnl_outcome"] is None
        assert data["processed_by_hermes"] is False


def test_log_decision_with_valid_runtime_context(tmp_path):
    """Test when config/runtime_context.json exists and has valid values."""
    temp_trails_dir = tmp_path / "data" / "decision_trails"
    dummy_file = tmp_path / "log_agent_decision.py"

    # Create the config/runtime_context.json file
    config_dir = tmp_path / "config"
    config_dir.mkdir(parents=True, exist_ok=True)
    config_file = config_dir / "runtime_context.json"

    mock_context = {
        "regime": "TRENDING_BULLISH",
        "volatility_multiplier": 1.5,
        "cross_asset_correlation_flag": True
    }

    with open(config_file, "w") as f:
        json.dump(mock_context, f)

    with patch("log_agent_decision.TRAILS_DIR", str(temp_trails_dir)), \
         patch("log_agent_decision.__file__", str(dummy_file)):

        filepath = log_decision("agent_rc", "GBPUSD", "SELL", 0.75)

        # Verify file is created in temp directory
        assert os.path.exists(filepath)

        # Verify JSON content maps correctly
        with open(filepath, "r") as f:
            data = json.load(f)

        assert data["runtime_context"]["active_regime"] == "TRENDING_BULLISH"
        assert data["runtime_context"]["volatility_multiplier"] == 1.5
        assert data["runtime_context"]["cross_asset_correlation_flag"] is True


def test_log_decision_with_invalid_runtime_context(tmp_path):
    """Test that log_decision handles malformed runtime_context.json gracefully."""
    temp_trails_dir = tmp_path / "data" / "decision_trails"
    dummy_file = tmp_path / "log_agent_decision.py"

    # Create an invalid config/runtime_context.json file
    config_dir = tmp_path / "config"
    config_dir.mkdir(parents=True, exist_ok=True)
    config_file = config_dir / "runtime_context.json"

    with open(config_file, "w") as f:
        f.write("{invalid_json: state}")

    with patch("log_agent_decision.TRAILS_DIR", str(temp_trails_dir)), \
         patch("log_agent_decision.__file__", str(dummy_file)):

        filepath = log_decision("agent_rc_fail", "USDJPY", "BUY", 0.50)

        # Verify file is created in temp directory and fallback values are used
        assert os.path.exists(filepath)

        with open(filepath, "r") as f:
            data = json.load(f)

        assert data["runtime_context"]["active_regime"] == "UNKNOWN"
        assert data["runtime_context"]["volatility_multiplier"] == 1.0
        assert data["runtime_context"]["cross_asset_correlation_flag"] is False


@pytest.mark.parametrize("conviction,expected_gate", [
    (0.83, True),
    (0.82001, True),
    (0.82, False),
    (0.81, False),
    (0.50, False)
])
def test_log_decision_epistemic_gate_cleared(tmp_path, conviction, expected_gate):
    """Test the epistemic_gate_cleared threshold logic (> 0.82 is True, <= 0.82 is False)."""
    temp_trails_dir = tmp_path / "data" / "decision_trails"
    dummy_file = tmp_path / "log_agent_decision.py"

    with patch("log_agent_decision.TRAILS_DIR", str(temp_trails_dir)), \
         patch("log_agent_decision.__file__", str(dummy_file)):

        filepath = log_decision("test_gate", "BTCUSD", "BUY", conviction)

        assert os.path.exists(filepath)
        with open(filepath, "r") as f:
            data = json.load(f)

        assert data["guardrail_states"]["epistemic_gate_cleared"] is expected_gate
