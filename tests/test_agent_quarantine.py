import unittest
import json
import logging
from unittest.mock import MagicMock, patch
from pathlib import Path
from agent_quarantine import QuarantineRegistry, AgentState

class TestQuarantineRegistryIO(unittest.TestCase):
    def setUp(self):
        # We use a non-existent path to avoid triggering _load in __init__
        # unless we explicitly want to test it.
        self.test_path = "test_agents.json"
        with patch('agent_quarantine.Path.exists', return_value=False):
            self.registry = QuarantineRegistry(persist_path=self.test_path)

    def test_save_success(self):
        """Test that _save successfully writes to the file."""
        self.registry.register("test_agent", AgentState(is_initialized=True))

        with patch.object(Path, "write_text") as mock_write:
            self.registry._save()
            mock_write.assert_called_once()
            # Verify the content written
            args, kwargs = mock_write.call_args
            written_data = json.loads(args[0])
            self.assertIn("test_agent", written_data)
            self.assertTrue(written_data["test_agent"]["is_initialized"])

    def test_save_os_error(self):
        """Test that _save handles OSError gracefully."""
        self.registry.register("test_agent", AgentState(is_initialized=True))

        with patch.object(Path, "write_text", side_effect=OSError("Disk full")):
            # Should not raise exception
            try:
                self.registry._save()
            except OSError:
                self.fail("_save() raised OSError unexpectedly")

    def test_load_success(self):
        """Test that _load successfully reads from the file."""
        sample_data = {
            "hmm": {
                "is_initialized": True,
                "training_episodes": 1000,
                "version": "1.0",
                "last_updated": "2023-01-01T00:00:00Z",
                "notes": "Test notes"
            }
        }

        with patch.object(Path, "read_text", return_value=json.dumps(sample_data)):
            self.registry._load()

        self.assertIn("hmm", self.registry._agents)
        self.assertEqual(self.registry._agents["hmm"].training_episodes, 1000)
        self.assertTrue(self.registry._agents["hmm"].is_initialized)

    def test_load_os_error(self):
        """Test that _load handles OSError gracefully."""
        with patch.object(Path, "read_text", side_effect=OSError("Permission denied")):
            with self.assertLogs("AgentQuarantine", level="WARNING") as cm:
                self.registry._load()
                self.assertTrue(any("Could not load agent states" in output for output in cm.output))

    def test_load_json_decode_error(self):
        """Test that _load handles JSONDecodeError gracefully."""
        with patch.object(Path, "read_text", return_value="invalid json"):
            with self.assertLogs("AgentQuarantine", level="WARNING") as cm:
                self.registry._load()
                self.assertTrue(any("Could not load agent states" in output for output in cm.output))

    def test_load_type_error(self):
        """Test that _load handles TypeError (e.g. malformed data fields) gracefully."""
        # Missing required field or invalid arguments for AgentState
        sample_data = {
            "broken_agent": {
                "is_initialized": True,
                "unknown_field": "error"
            }
        }
        with patch.object(Path, "read_text", return_value=json.dumps(sample_data)):
            with self.assertLogs("AgentQuarantine", level="WARNING") as cm:
                self.registry._load()
                self.assertTrue(any("Could not load agent states" in output for output in cm.output))

if __name__ == "__main__":
    unittest.main()
