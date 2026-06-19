import pytest
import json
import os
import uuid
import time
from unittest.mock import patch, mock_open, MagicMock
from log_agent_decision import log_decision

@patch("log_agent_decision.os.makedirs")
@patch("log_agent_decision.time.time")
@patch("log_agent_decision.uuid.uuid4")
@patch("log_agent_decision.os.path.exists")
@patch("builtins.open", new_callable=mock_open)
def test_log_decision_success(mock_file, mock_exists, mock_uuid, mock_time, mock_makedirs):
    # Setup mocks
    mock_time.return_value = 1625097600.0  # 2021-07-01T00:00:00
    mock_uuid_val = uuid.UUID("12345678-1234-5678-1234-567812345678")
    mock_uuid.return_value = mock_uuid_val

    # Scenario: runtime_context.json exists and has data
    def exists_side_effect(path):
        if "runtime_context.json" in path:
            return True
        return False
    mock_exists.side_effect = exists_side_effect

    runtime_context_data = {"regime": "TRENDING", "volatility_multiplier": 1.5}
    runtime_context_json = json.dumps(runtime_context_data)

    # Create separate mocks for reading and writing
    mock_read = mock_open(read_data=runtime_context_json).return_value
    mock_write = mock_open().return_value

    # builtins.open is called twice: once for reading context, once for writing log
    mock_file.side_effect = [mock_read, mock_write]

    # Call the function
    agent = "TestAgent"
    symbol = "EURUSD"
    direction = "BUY"
    conviction = 0.85

    filepath = log_decision(agent, symbol, direction, conviction)

    # Verify directory creation
    mock_makedirs.assert_called_once()

    # Verify writing the log file
    written_data = "".join(c.args[0] for c in mock_write.write.call_args_list)
    payload = json.loads(written_data)

    assert payload["id"] == str(mock_uuid_val)
    assert payload["agent"] == agent
    assert payload["symbol"] == symbol
    assert payload["target_direction"] == direction
    assert payload["calculated_conviction"] == conviction
    assert payload["timestamp_map"]["unix"] == 1625097600.0
    # Note: iso time calculation depends on local timezone if using utcfromtimestamp incorrectly,
    # but since it's a mock time, we expect a deterministic result.
    # In Python 3.12, utcfromtimestamp(1625097600.0) is '2021-07-01T00:00:00'
    assert payload["timestamp_map"]["iso"] == "2021-07-01T00:00:00Z"
    assert payload["runtime_context"]["active_regime"] == "TRENDING"
    assert payload["runtime_context"]["volatility_multiplier"] == 1.5
    assert payload["guardrail_states"]["epistemic_gate_cleared"] is True
    assert filepath.endswith(".json")

@patch("log_agent_decision.os.makedirs")
@patch("log_agent_decision.time.time")
@patch("log_agent_decision.uuid.uuid4")
@patch("log_agent_decision.os.path.exists")
@patch("builtins.open", new_callable=mock_open)
def test_log_decision_no_context(mock_file, mock_exists, mock_uuid, mock_time, mock_makedirs):
    # Setup mocks
    mock_time.return_value = 1625097600.0
    mock_uuid.return_value = uuid.UUID("12345678-1234-5678-1234-567812345678")
    mock_exists.return_value = False

    # Call the function
    agent = "TestAgent"
    symbol = "GBPUSD"
    direction = "SELL"
    conviction = 0.5

    log_decision(agent, symbol, direction, conviction)

    # Verify file was opened for writing (since no context file to read)
    mock_file.assert_called_once()

    # Check that we wrote the correct data
    written_data = "".join(c.args[0] for c in mock_file().write.call_args_list)
    payload = json.loads(written_data)

    assert payload["runtime_context"]["active_regime"] == "UNKNOWN"
    assert payload["runtime_context"]["volatility_multiplier"] == 1.0
    assert payload["guardrail_states"]["epistemic_gate_cleared"] is False

@patch("log_agent_decision.os.makedirs")
@patch("log_agent_decision.time.time")
@patch("log_agent_decision.os.path.exists")
@patch("builtins.open", side_effect=Exception("Disk full"))
def test_log_decision_error_handling(mock_file, mock_exists, mock_time, mock_makedirs):
    mock_exists.return_value = False
    # Should not raise exception
    try:
        log_decision("Agent", "EURUSD", "BUY", 0.9)
    except Exception as e:
        pytest.fail(f"log_decision raised {type(e).__name__} unexpectedly!")
