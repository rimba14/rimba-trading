import pytest
from opt.sentinel.production.sentinel_slow_loop import compute_enhanced_faiss_score

def test_compute_enhanced_faiss_score_empty():
    """
    Test that if raw_faiss_matches is empty, the function returns the fallback 0.5.
    """
    assert compute_enhanced_faiss_score([], 0.3) == 0.5
    assert compute_enhanced_faiss_score([], 0.0) == 0.5
    assert compute_enhanced_faiss_score([], 1.5) == 0.5

def test_compute_enhanced_faiss_score_single_perfect_match():
    """
    Test a single perfect match with no decay and no regime distance penalty.
    """
    matches = [
        {"similarity": 0.8, "delta_t_bars": 0, "historic_wasserstein": 0.25}
    ]
    # dt = 0 => w_time = exp(0) = 1.0
    # abs(hist_w - current_w) = 0 => w_regime = 1.0 / 1.0 = 1.0
    # weight = 1.0, score = 0.8
    assert compute_enhanced_faiss_score(matches, 0.25) == pytest.approx(0.8)

def test_compute_enhanced_faiss_score_decay_only():
    """
    Test matches with only time decay (constant regime, so w_regime = 1.0).
    """
    matches = [
        {"similarity": 1.0, "delta_t_bars": 0, "historic_wasserstein": 0.25},
        {"similarity": 0.5, "delta_t_bars": 500, "historic_wasserstein": 0.25}
    ]
    # Match 1:
    # w_time = exp(0) = 1.0
    # w_regime = 1.0 / 1.0 = 1.0
    # combined_weight_1 = 1.0

    # Match 2:
    # w_time = exp(-0.002 * 500) = exp(-1.0) = 0.36787944117144233
    # w_regime = 1.0
    # combined_weight_2 = 0.36787944117144233

    # Total weight = 1.3678794411714423
    # Weighted similarity sum = 1.0 * 1.0 + 0.5 * 0.36787944117144233 = 1.183939720585721
    # Expected output = 1.183939720585721 / 1.3678794411714423 = 0.865529232371901

    expected = 1.183939720585721 / 1.3678794411714423
    assert compute_enhanced_faiss_score(matches, 0.25) == pytest.approx(expected)

def test_compute_enhanced_faiss_score_regime_distance_only():
    """
    Test matches with only regime distance penalty (no time decay, delta_t_bars = 0).
    """
    matches = [
        {"similarity": 1.0, "delta_t_bars": 0, "historic_wasserstein": 0.25},
        {"similarity": 0.5, "delta_t_bars": 0, "historic_wasserstein": 1.25}
    ]
    # Match 1:
    # w_time = 1.0
    # w_regime = 1.0 / (1.0 + 0.0) = 1.0
    # combined_weight_1 = 1.0

    # Match 2:
    # w_time = 1.0
    # w_regime = 1.0 / (1.0 + abs(1.25 - 0.25)) = 1.0 / 2.0 = 0.5
    # combined_weight_2 = 0.5

    # Total weight = 1.5
    # Weighted similarity sum = 1.0 * 1.0 + 0.5 * 0.5 = 1.25
    # Expected output = 1.25 / 1.5 = 0.8333333333333334

    expected = 1.25 / 1.5
    assert compute_enhanced_faiss_score(matches, 0.25) == pytest.approx(expected)

def test_compute_enhanced_faiss_score_combined():
    """
    Test matches with both time decay and regime distance penalty.
    """
    matches = [
        {"similarity": 0.9, "delta_t_bars": 100, "historic_wasserstein": 0.15},
        {"similarity": 0.4, "delta_t_bars": 1000, "historic_wasserstein": 0.85}
    ]
    # Match 1:
    # w_time = exp(-0.2) = 0.8187307530779818
    # w_regime = 1 / (1 + abs(0.15 - 0.35)) = 1 / 1.2 = 0.8333333333333334
    # weight_1 = 0.8187307530779818 * 0.8333333333333334 = 0.6822756275649849
    # score_1 = 0.9 * 0.6822756275649849 = 0.6140480648084864

    # Match 2:
    # w_time = exp(-2.0) = 0.1353352832366127
    # w_regime = 1 / (1 + abs(0.85 - 0.35)) = 1 / 1.5 = 0.6666666666666666
    # weight_2 = 0.1353352832366127 * 0.6666666666666666 = 0.0902235221577418
    # score_2 = 0.4 * 0.0902235221577418 = 0.03608940886309672

    # Total weight = 0.6822756275649849 + 0.0902235221577418 = 0.7724991497227267
    # Weighted sum = 0.6140480648084864 + 0.03608940886309672 = 0.6501374736715831
    # Expected = 0.6501374736715831 / 0.7724991497227267 = 0.8416028340030371

    expected = 0.8416028340030371
    assert compute_enhanced_faiss_score(matches, 0.35) == pytest.approx(expected)

def test_compute_enhanced_faiss_score_extreme_values():
    """
    Test with extreme input values: very large dt resulting in near-zero weight,
    very large regime distance resulting in near-zero weight, and zero similarities.
    """
    matches = [
        {"similarity": 0.0, "delta_t_bars": 0, "historic_wasserstein": 0.25},
        {"similarity": 1.0, "delta_t_bars": 100000, "historic_wasserstein": 0.25}, # Exp decay makes weight approx 0
        {"similarity": 1.0, "delta_t_bars": 0, "historic_wasserstein": 100000.0}   # Distance makes weight approx 0
    ]

    # Match 1: weight = 1.0, score = 0.0
    # Match 2: weight = exp(-200) * 1.0 = near 0
    # Match 3: weight = 1.0 * (1 / 100001) = near 0
    # The output should be very close to 0.0 because the high-similarity matches have virtually zero weight.

    result = compute_enhanced_faiss_score(matches, 0.25)
    assert result == pytest.approx(0.0, abs=1e-4)
