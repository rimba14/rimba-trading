import json
import logging
from pathlib import Path
from unittest.mock import patch, MagicMock
import pytest
from agent_quarantine import QuarantineRegistry, AgentState

def test_load_success():
    """Test successful loading of valid JSON data."""
    data = {
        "test_agent": {
            "is_initialized": True,
            "training_episodes": 1000,
            "version": "1.0",
            "last_updated": "2023-01-01T00:00:00Z",
            "notes": "Test notes"
        }
    }
    with patch.object(Path, "exists", return_value=True), \
         patch.object(Path, "read_text", return_value=json.dumps(data)):
        registry = QuarantineRegistry(persist_path="test_states.json")
        # _load is called in __init__ if path exists
        assert "test_agent" in registry._agents
        assert registry._agents["test_agent"].is_initialized is True
        assert registry._agents["test_agent"].training_episodes == 1000
        assert registry._agents["test_agent"].notes == "Test notes"

def test_load_os_error():
    """Test handling of OSError when reading the persistence file."""
    with patch.object(Path, "exists", return_value=True), \
         patch.object(Path, "read_text", side_effect=OSError("Disk failure")), \
         patch("agent_quarantine.logger") as mock_logger:
        registry = QuarantineRegistry(persist_path="test_states.json")
        mock_logger.warning.assert_called()
        # Verify the warning message contains expected info
        args, kwargs = mock_logger.warning.call_args
        assert "[Quarantine] Could not load agent states" in args[0]
        assert "Disk failure" in str(args[1])

def test_load_json_decode_error():
    """Test handling of json.JSONDecodeError when the file contains invalid JSON."""
    with patch.object(Path, "exists", return_value=True), \
         patch.object(Path, "read_text", return_value="invalid { json"), \
         patch("agent_quarantine.logger") as mock_logger:
        registry = QuarantineRegistry(persist_path="test_states.json")
        mock_logger.warning.assert_called()
        args, kwargs = mock_logger.warning.call_args
        assert "[Quarantine] Could not load agent states" in args[0]

def test_load_type_error():
    """Test handling of TypeError when the JSON data doesn't match the AgentState schema."""
    # Missing 'is_initialized' which is required
    data = {"test_agent": {"training_episodes": 100}}
    with patch.object(Path, "exists", return_value=True), \
         patch.object(Path, "read_text", return_value=json.dumps(data)), \
         patch("agent_quarantine.logger") as mock_logger:
        registry = QuarantineRegistry(persist_path="test_states.json")
        mock_logger.warning.assert_called()
        args, kwargs = mock_logger.warning.call_args
        assert "[Quarantine] Could not load agent states" in args[0]

def test_save_success():
    """Test successful saving of agent states."""
    with patch.object(Path, "exists", return_value=False):
        registry = QuarantineRegistry(persist_path="test_states.json")

    registry._persist_path = MagicMock(spec=Path)
    registry._agents["test_agent"] = AgentState(is_initialized=True, training_episodes=500)

    registry._save()
    registry._persist_path.write_text.assert_called()
    call_args = registry._persist_path.write_text.call_args
    saved_data = json.loads(call_args[0][0])
    assert "test_agent" in saved_data
    assert saved_data["test_agent"]["is_initialized"] is True
    assert saved_data["test_agent"]["training_episodes"] == 500

def test_save_os_error():
    """Test handling of OSError during save (should pass silently)."""
    with patch.object(Path, "exists", return_value=False):
        registry = QuarantineRegistry(persist_path="test_states.json")

    registry._persist_path = MagicMock(spec=Path)
    registry._persist_path.write_text.side_effect = OSError("No space left on device")
    registry._agents["test_agent"] = AgentState(is_initialized=True)

    # Should not raise exception
    registry._save()
    registry._persist_path.write_text.assert_called()

def test_save_no_persist_path():
    """Test save when persist_path is None."""
    registry = QuarantineRegistry(persist_path=None)
    registry._agents["test_agent"] = AgentState(is_initialized=True)
    # Should return early and do nothing
    registry._save()
    assert registry._persist_path is None
