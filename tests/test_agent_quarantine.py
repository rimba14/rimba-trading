import pytest
import json
import os
import shutil
from unittest.mock import patch
from pathlib import Path
from agent_quarantine import AgentState, QuarantineRegistry, FilterResult, MIN_TRAINING_EPISODES

def test_agent_state_qualification():
    # Qualified RL agent
    s1 = AgentState(is_initialized=True, training_episodes=MIN_TRAINING_EPISODES + 1)
    assert s1.is_qualified is True
    assert s1.disqualification_reason is None

    # Uninitialized agent
    s2 = AgentState(is_initialized=False, training_episodes=MIN_TRAINING_EPISODES + 1)
    assert s2.is_qualified is False
    assert "uninitialised" in s2.disqualification_reason

    # Insufficient training
    s3 = AgentState(is_initialized=True, training_episodes=MIN_TRAINING_EPISODES - 1)
    assert s3.is_qualified is False
    assert "insufficient training" in s3.disqualification_reason

    # Non-RL agent (training_episodes=None)
    s4 = AgentState(is_initialized=True, training_episodes=None)
    assert s4.is_qualified is True

def test_registry_registration(tmp_path):
    persist_path = tmp_path / "states.json"
    registry = QuarantineRegistry(persist_path=str(persist_path))

    registry.register("test_agent", AgentState(is_initialized=True, training_episodes=1000))
    assert "test_agent" in registry._agents
    assert registry._agents["test_agent"].is_qualified is True
    assert persist_path.exists()

def test_registry_update(tmp_path):
    persist_path = tmp_path / "states.json"
    registry = QuarantineRegistry(persist_path=str(persist_path))

    registry.register("test_agent", AgentState(is_initialized=False, training_episodes=0))
    assert registry._agents["test_agent"].is_qualified is False

    registry.update("test_agent", is_initialized=True, training_episodes=1000)
    assert registry._agents["test_agent"].is_qualified is True
    assert registry._agents["test_agent"].last_updated is not None

def test_registry_save_error_handling(tmp_path):
    persist_path = tmp_path / "states.json"
    registry = QuarantineRegistry(persist_path=str(persist_path))
    registry.register("test_agent", AgentState(is_initialized=True))

    # Mock Path.write_text to raise OSError
    with patch.object(Path, "write_text", side_effect=OSError("Disk full")):
        # This should not raise an exception
        registry._save()

def test_registry_load(tmp_path):
    persist_path = tmp_path / "states.json"
    data = {
        "agent1": {
            "is_initialized": True,
            "training_episodes": 1000,
            "version": "1.0",
            "last_updated": "2023-01-01T00:00:00Z",
            "notes": "test"
        }
    }
    persist_path.write_text(json.dumps(data))

    registry = QuarantineRegistry(persist_path=str(persist_path))
    assert "agent1" in registry._agents
    assert registry._agents["agent1"].is_initialized is True
    assert registry._agents["agent1"].training_episodes == 1000

def test_registry_load_error_handling(tmp_path):
    persist_path = tmp_path / "corrupt.json"
    persist_path.write_text("invalid json")

    # This should log a warning but not raise an exception
    registry = QuarantineRegistry(persist_path=str(persist_path))
    assert len(registry._agents) == 0

    # Test OSError on read
    with patch.object(Path, "read_text", side_effect=OSError("Read error")):
        registry = QuarantineRegistry(persist_path=str(persist_path))
        assert len(registry._agents) == 0

def test_registry_filter_agents(tmp_path):
    registry = QuarantineRegistry(persist_path=None)
    registry.register("good", AgentState(is_initialized=True, training_episodes=1000))
    registry.register("bad", AgentState(is_initialized=False))

    scores = {"good": 0.8, "bad": 0.5, "unknown": 0.6}

    # Standard mode (unknown passed through)
    res = registry.filter_agents(scores, strict=False)
    assert "good" in res.filtered_scores
    assert "bad" not in res.filtered_scores
    assert "unknown" in res.filtered_scores
    assert res.quarantined["bad"] == "uninitialised weights"

    # Strict mode (unknown stripped)
    res_strict = registry.filter_agents(scores, strict=True)
    assert "good" in res_strict.filtered_scores
    assert "bad" not in res_strict.filtered_scores
    assert "unknown" not in res_strict.filtered_scores
    assert res_strict.quarantined["unknown"] == "not registered (strict mode)"

def test_dynamic_sre_quarantine(tmp_path):
    # Mocking the edge decay sentinel quarantine hook
    registry = QuarantineRegistry(persist_path=None)
    scores = {"alpha_agent": 0.9}

    # Create a mock state file
    cache_dir = Path("oracle_cache")
    state_file = cache_dir / "edge_decay_state.json"
    cache_dir.mkdir(exist_ok=True)
    state_file.write_text(json.dumps({"agent_tier": {"alpha_agent": "QUARANTINED"}}))

    try:
        res = registry.filter_agents(scores)
        assert "alpha_agent" not in res.filtered_scores
        assert "alpha_agent" in res.quarantined
        assert "Edge Decay" in res.quarantined["alpha_agent"]
    finally:
        if cache_dir.exists():
            shutil.rmtree(cache_dir)
