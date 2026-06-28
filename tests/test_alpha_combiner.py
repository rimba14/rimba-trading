import pytest
import numpy as np
from alpha_combiner import AlphaCombiner

def test_check_consensus_empty_scores():
    combiner = AlphaCombiner()
    # Empty scores should return True
    assert combiner.check_consensus({}, 0.5) is True

def test_check_consensus_single_score():
    combiner = AlphaCombiner()
    # Single score should return True as divergence cannot be calculated
    assert combiner.check_consensus({"agent1": 0.5}, 0.5) is True

def test_check_consensus_all_nan_scores():
    combiner = AlphaCombiner()
    # All NaN scores should result in empty vals and return True
    assert combiner.check_consensus({"agent1": np.nan, "agent2": np.nan}, 0.5) is True

def test_check_consensus_one_valid_one_nan():
    combiner = AlphaCombiner()
    # One valid score and one NaN should result in len(vals) == 1 and return True
    assert combiner.check_consensus({"a1": 0.5, "a2": np.nan}, 0.5) is True

def test_check_consensus_normal_cases():
    combiner = AlphaCombiner()

    # Base case: threshold is 0.30 (Directive 1)
    # Divergence 0.25
    assert combiner.check_consensus({"a1": 0.5, "a2": 0.75}, 0.5) is True
    # Divergence 0.31
    assert combiner.check_consensus({"a1": 0.5, "a2": 0.81}, 0.5) is False

def test_check_consensus_p_expanded():
    combiner = AlphaCombiner()
    # Expanded case: P > 0.85, threshold is 0.40
    # Divergence 0.35
    assert combiner.check_consensus({"a1": 0.5, "a2": 0.85}, 0.9) is True
    # Divergence 0.41
    assert combiner.check_consensus({"a1": 0.5, "a2": 0.91}, 0.9) is False

def test_check_consensus_p_low():
    combiner = AlphaCombiner()
    # P < 0.15 should also expand threshold to 0.40
    assert combiner.check_consensus({"a1": 0.1, "a2": 0.45}, 0.1) is True # divergence 0.35 <= 0.40
    assert combiner.check_consensus({"a1": 0.1, "a2": 0.51}, 0.1) is False # divergence 0.41 > 0.40

def test_check_consensus_tightened():
    combiner = AlphaCombiner()
    # Tightened case: tighten=True, threshold is 0.15 (Directive Omega)
    # Divergence 0.10
    assert combiner.check_consensus({"a1": 0.5, "a2": 0.6}, 0.5, tighten=True) is True
    # Divergence 0.16
    assert combiner.check_consensus({"a1": 0.5, "a2": 0.66}, 0.5, tighten=True) is False
