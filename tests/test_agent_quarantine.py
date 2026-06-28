import unittest
import json
import os
import logging
from pathlib import Path
from unittest.mock import patch, MagicMock, mock_open
from datetime import datetime, timezone

from agent_quarantine import AgentState, QuarantineRegistry, FilterResult, MIN_TRAINING_EPISODES

class TestAgentQuarantine(unittest.TestCase):
    def setUp(self):
        self.test_persist_path = "test_agent_states.json"
        if os.path.exists(self.test_persist_path):
            os.remove(self.test_persist_path)
        # Avoid loading existing file during init if it happened to exist
        with patch("pathlib.Path.exists", return_value=False):
            self.registry = QuarantineRegistry(persist_path=self.test_persist_path)

    def tearDown(self):
        if os.path.exists(self.test_persist_path):
            os.remove(self.test_persist_path)

    def test_agent_state_qualification(self):
        # Case 1: Uninitialized
        state = AgentState(is_initialized=False)
        self.assertFalse(state.is_qualified)
        self.assertEqual(state.disqualification_reason, "uninitialised weights")

        # Case 2: Insufficient training
        state = AgentState(is_initialized=True, training_episodes=MIN_TRAINING_EPISODES - 1)
        self.assertFalse(state.is_qualified)
        self.assertIn("insufficient training", state.disqualification_reason)

        # Case 3: Qualified (RL agent)
        state = AgentState(is_initialized=True, training_episodes=MIN_TRAINING_EPISODES)
        self.assertTrue(state.is_qualified)
        self.assertIsNone(state.disqualification_reason)

        # Case 4: Qualified (Non-RL agent)
        state = AgentState(is_initialized=True, training_episodes=None)
        self.assertTrue(state.is_qualified)
        self.assertIsNone(state.disqualification_reason)

    def test_load_os_error(self):
        with patch("pathlib.Path.read_text", side_effect=OSError("Disk full")):
            with self.assertLogs("AgentQuarantine", level="WARNING") as cm:
                self.registry._load()
                self.assertIn("Could not load agent states: Disk full", cm.output[0])

    def test_load_json_decode_error(self):
        with patch("pathlib.Path.read_text", return_value="invalid json"):
            with self.assertLogs("AgentQuarantine", level="WARNING") as cm:
                self.registry._load()
                self.assertIn("Could not load agent states", cm.output[0])

    def test_load_type_error(self):
        # Missing required field 'is_initialized'
        invalid_data = json.dumps({"agent1": {"training_episodes": 100}})
        with patch("pathlib.Path.read_text", return_value=invalid_data):
            with self.assertLogs("AgentQuarantine", level="WARNING") as cm:
                self.registry._load()
                self.assertIn("Could not load agent states", cm.output[0])

    def test_save_os_error(self):
        self.registry.register("test_agent", AgentState(is_initialized=True))
        with patch("pathlib.Path.write_text", side_effect=OSError("Permission denied")):
            # _save is called by register, but it swallows OSError
            # So we call it directly to verify it doesn't crash
            self.registry._save()
            # No exception should be raised

    def test_register_and_update(self):
        # Register
        state = AgentState(is_initialized=True, training_episodes=1000)
        self.registry.register("agent1", state)
        self.assertIn("agent1", self.registry._agents)
        self.assertTrue(Path(self.test_persist_path).exists())

        # Update
        self.registry.update("agent1", training_episodes=2000, notes="updated")
        updated_state = self.registry._agents["agent1"]
        self.assertEqual(updated_state.training_episodes, 2000)
        self.assertEqual(updated_state.notes, "updated")
        self.assertIsNotNone(updated_state.last_updated)

        # Update non-existent
        with self.assertRaises(KeyError):
            self.registry.update("non_existent", is_initialized=True)

    def test_filter_agents(self):
        self.registry.register("qualified", AgentState(is_initialized=True, training_episodes=1000))
        self.registry.register("quarantined", AgentState(is_initialized=False))

        scores = {
            "qualified": 0.8,
            "quarantined": 0.5,
            "unregistered": 0.7
        }

        # Default mode (not strict)
        res = self.registry.filter_agents(scores)
        self.assertIn("qualified", res.filtered_scores)
        self.assertNotIn("quarantined", res.filtered_scores)
        self.assertIn("unregistered", res.filtered_scores)
        self.assertIn("quarantined", res.quarantined)

        # Strict mode
        res_strict = self.registry.filter_agents(scores, strict=True)
        self.assertIn("qualified", res_strict.filtered_scores)
        self.assertNotIn("quarantined", res_strict.filtered_scores)
        self.assertNotIn("unregistered", res_strict.filtered_scores)
        self.assertIn("unregistered", res_strict.quarantined)

    def test_dynamic_quarantine(self):
        state_file = "oracle_cache/edge_decay_state.json"
        decay_data = {
            "agent_tier": {
                "dynamic_bad": "QUARANTINED",
                "dynamic_good": "ACTIVE"
            }
        }

        # Mocking the dynamic SRE quarantine file
        with patch("os.path.exists", return_value=True), \
             patch("builtins.open", mock_open(read_data=json.dumps(decay_data))):

            scores = {
                "dynamic_bad": 0.9,
                "dynamic_good": 0.8
            }
            res = self.registry.filter_agents(scores)
            self.assertNotIn("dynamic_bad", res.filtered_scores)
            self.assertIn("dynamic_good", res.filtered_scores)
            self.assertIn("dynamic_bad", res.quarantined)

    def test_audit_and_require(self):
        self.registry.register("test_agent", AgentState(is_initialized=True, training_episodes=1000))

        # Audit
        audit_data = self.registry.audit()
        self.assertIn("test_agent", audit_data)
        self.assertTrue(audit_data["test_agent"]["qualified"])

        # Require decorator - qualified
        @self.registry.require("test_agent")
        def mock_score():
            return 1.0

        self.assertEqual(mock_score(), 1.0)

        # Require decorator - quarantined
        self.registry.update("test_agent", is_initialized=False)
        self.assertEqual(mock_score(), 0.0)

        # Require decorator - unregistered (treated as qualified if not in registry and not strict)
        @self.registry.require("unregistered")
        def mock_score_unreg():
            return 0.5
        self.assertEqual(mock_score_unreg(), 0.5)

if __name__ == "__main__":
    unittest.main()
