import pytest
import numpy as np
from opt.sentinel.production.sentinel_slow_loop import compute_enhanced_faiss_score

def test_compute_enhanced_faiss_score_empty():
    # Empty raw matches list should return the default 0.5 value
    result = compute_enhanced_faiss_score([], 0.3)
    assert result == 0.5

def test_compute_enhanced_faiss_score_single_match():
    # Single match should yield score equal to its similarity because the weight cancels out in the division
    match = {"similarity": 0.8, "delta_t_bars": 5, "historic_wasserstein": 0.2}
    result = compute_enhanced_faiss_score([match], 0.3)
    assert pytest.approx(result) == 0.8

def test_compute_enhanced_faiss_score_multiple_matches():
    # Verify math is executed correctly with multiple matches
    matches = [
        {"similarity": 0.8, "delta_t_bars": 5, "historic_wasserstein": 0.2},
        {"similarity": 0.5, "delta_t_bars": 20, "historic_wasserstein": 0.4}
    ]
    current_wasserstein = 0.3

    # Let's manually compute:
    # Match 1:
    # w_time1 = np.exp(-0.002 * 5) = np.exp(-0.01) = 0.9900498337491681
    # w_regime1 = 1.0 / (1.0 + abs(0.2 - 0.3)) = 1.0 / 1.1 = 0.9090909090909091
    # combined_weight1 = w_time1 * w_regime1 = 0.9000453034083347
    # score1 = 0.8 * combined_weight1 = 0.7200362427266677

    # Match 2:
    # w_time2 = np.exp(-0.002 * 20) = np.exp(-0.04) = 0.9607894391523232
    # w_regime2 = 1.0 / (1.0 + abs(0.4 - 0.3)) = 1.0 / 1.1 = 0.9090909090909091
    # combined_weight2 = w_time2 * w_regime2 = 0.8734449446839301
    # score2 = 0.5 * combined_weight2 = 0.43672247234196505

    # Total Weight = combined_weight1 + combined_weight2 = 1.7734902480922648
    # Total Score = score1 + score2 = 1.1567587150686328
    # Expected Result = Total Score / Total Weight = 0.6522498254881069

    expected = (0.8 * np.exp(-0.01) / 1.1 + 0.5 * np.exp(-0.04) / 1.1) / (np.exp(-0.01) / 1.1 + np.exp(-0.04) / 1.1)

    result = compute_enhanced_faiss_score(matches, current_wasserstein)
    assert pytest.approx(result) == expected

def test_compute_enhanced_faiss_score_time_decay_penalty():
    # Match with higher delta_t_bars should have less weight/contribution
    # We compare two matches:
    # Match A has higher similarity (0.9) but larger decay (delta_t_bars=1000)
    # Match B has lower similarity (0.4) but smaller decay (delta_t_bars=0)
    # With large decay, the result should drift closer to Match B's similarity (0.4)
    matches_large_decay = [
        {"similarity": 0.9, "delta_t_bars": 1000, "historic_wasserstein": 0.3},
        {"similarity": 0.4, "delta_t_bars": 0, "historic_wasserstein": 0.3}
    ]
    result_large_decay = compute_enhanced_faiss_score(matches_large_decay, 0.3)

    matches_small_decay = [
        {"similarity": 0.9, "delta_t_bars": 0, "historic_wasserstein": 0.3},
        {"similarity": 0.4, "delta_t_bars": 0, "historic_wasserstein": 0.3}
    ]
    result_small_decay = compute_enhanced_faiss_score(matches_small_decay, 0.3)

    # Because Match A's similarity is higher, decaying Match A more pulls the combined score down
    assert result_large_decay < result_small_decay

def test_compute_enhanced_faiss_score_regime_distance_penalty():
    # Match with higher absolute difference in historic and current Wasserstein state should have less weight/contribution
    # Match A has higher similarity (0.9) but larger regime distance (hist_w = 0.9, current_w = 0.1, delta = 0.8)
    # Match B has lower similarity (0.4) but smaller regime distance (hist_w = 0.1, current_w = 0.1, delta = 0.0)
    # Larger regime distance on Match A should pull the combined score down closer to Match B (0.4)
    matches_large_regime_dist = [
        {"similarity": 0.9, "delta_t_bars": 0, "historic_wasserstein": 0.9},
        {"similarity": 0.4, "delta_t_bars": 0, "historic_wasserstein": 0.1}
    ]
    result_large_regime_dist = compute_enhanced_faiss_score(matches_large_regime_dist, 0.1)

    matches_small_regime_dist = [
        {"similarity": 0.9, "delta_t_bars": 0, "historic_wasserstein": 0.1},
        {"similarity": 0.4, "delta_t_bars": 0, "historic_wasserstein": 0.1}
    ]
    result_small_regime_dist = compute_enhanced_faiss_score(matches_small_regime_dist, 0.1)

    # Larger regime penalty on higher similarity match pulls the overall score down
    assert result_large_regime_dist < result_small_regime_dist
