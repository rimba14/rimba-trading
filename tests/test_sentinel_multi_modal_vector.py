import pytest
import numpy as np
import pandas as pd
from unittest.mock import patch
from opt.sentinel.production.sentinel_slow_loop import (
    compile_sentinel_multi_modal_vector,
    WASSERSTEIN_MAX_THRESHOLD,
    logit,
    compute_enhanced_faiss_score,
)

def test_wasserstein_trust_gate_triggered():
    # 1. Epistemic gate triggers if w_state exceeds threshold
    market_df = pd.DataFrame([{
        "sentiment_score": 0.6,
        "kronos_prob": 0.55,
        "xgboost_prob": 0.7,
        "close": 1.1000
    }])
    runtime_state = {"wasserstein_state": WASSERSTEIN_MAX_THRESHOLD + 0.05}
    raw_faiss_matches = []

    feature_vector, is_anomaly = compile_sentinel_multi_modal_vector(
        market_df, raw_faiss_matches, runtime_state
    )

    assert feature_vector is None
    assert is_anomaly is True


def test_standard_flow_no_alphas():
    # 2. Normal flow without alpha registry integration
    market_df = pd.DataFrame([{
        "sentiment_score": 0.6,
        "kronos_prob": 0.55,
        "xgboost_prob": 0.7,
        "close": 1.1000
    }])
    runtime_state = {"wasserstein_state": 0.3}

    # Simple match with deterministic values
    # dt = 5, hist_w = 0.35, sim = 0.8
    # combined_weight = w_time * w_regime
    # w_time = np.exp(-0.002 * 5) = np.exp(-0.01)
    # w_regime = 1.0 / (1.0 + abs(0.35 - 0.3)) = 1.0 / 1.05
    raw_faiss_matches = [{"similarity": 0.8, "delta_t_bars": 5, "historic_wasserstein": 0.35}]

    # We patch hot_load_qlib_alpha_registry to return an empty dict, so no dynamic alphas are run
    with patch("opt.sentinel.production.sentinel_slow_loop.hot_load_qlib_alpha_registry", return_value={}):
        feature_vector, is_anomaly = compile_sentinel_multi_modal_vector(
            market_df, raw_faiss_matches, runtime_state
        )

    assert is_anomaly is False
    assert feature_vector is not None
    # Expected base features: ["xgboost_prob", "kronos_prob", "sentiment_divergence_delta", "faiss_similarity_calibrated"]
    assert len(feature_vector) == 4

    # Verify values
    expected_xgboost_prob = 0.7
    expected_kronos_prob = 0.55
    expected_sentiment_div = abs(logit(0.6) - logit(0.55))
    expected_faiss_calibrated = compute_enhanced_faiss_score(raw_faiss_matches, 0.3)

    assert pytest.approx(feature_vector[0]) == expected_xgboost_prob
    assert pytest.approx(feature_vector[1]) == expected_kronos_prob
    assert pytest.approx(feature_vector[2]) == expected_sentiment_div
    assert pytest.approx(feature_vector[3]) == expected_faiss_calibrated


def test_flow_with_mocked_alpha_formulas():
    # 3. Flow with dynamic alpha registry returning formulas
    mock_registry = {
        "alpha_ref": {"formula": "Ref($close, 5)"},
        "alpha_mean": {"formula": "Mean($close, 10)"},
        "alpha_std": {"formula": "Std($close, 20)"},
        "alpha_delta": {"formula": "Delta($close, 1)"}
    }

    # Create market dataframe with 30 rows to ensure rolling std and mean functions have enough data
    np.random.seed(42)
    closes = np.linspace(1.1000, 1.1500, 30)
    market_df = pd.DataFrame({
        "sentiment_score": [0.6] * 30,
        "kronos_prob": [0.55] * 30,
        "xgboost_prob": [0.7] * 30,
        "close": closes
    })

    runtime_state = {"wasserstein_state": 0.25}
    raw_faiss_matches = [] # Will default to 0.5 calibrated similarity score

    with patch("opt.sentinel.production.sentinel_slow_loop.hot_load_qlib_alpha_registry", return_value=mock_registry):
        feature_vector, is_anomaly = compile_sentinel_multi_modal_vector(
            market_df, raw_faiss_matches, runtime_state
        )

    assert is_anomaly is False
    assert feature_vector is not None

    # Base features (4) + Mocked alpha features (4) = 8 elements
    assert len(feature_vector) == 8

    # Get last elements to verify manually
    # Ref($close, 5) -> close.shift(5) -> close at index -6
    expected_ref = closes[-6]
    # Mean($close, 10) -> last 10 close values average
    expected_mean = closes[-10:].mean()
    # Std($close, 20) -> last 20 close values std (using pandas ddof=1)
    expected_std = pd.Series(closes[-20:]).std()
    # Delta($close, 1) -> close.diff(1) -> close[-1] - close[-2]
    expected_delta = closes[-1] - closes[-2]

    # Features mask order: base_features + dynamic_alphas
    # base_features: ["xgboost_prob", "kronos_prob", "sentiment_divergence_delta", "faiss_similarity_calibrated"]
    # dynamic_alphas: ["alpha_ref", "alpha_mean", "alpha_std", "alpha_delta"]
    assert pytest.approx(feature_vector[4]) == expected_ref
    assert pytest.approx(feature_vector[5]) == expected_mean
    assert pytest.approx(feature_vector[6]) == expected_std
    assert pytest.approx(feature_vector[7]) == expected_delta


def test_corrupted_non_finite_values_check():
    # 4. If any output feature is np.nan or inf, should trigger anomaly (None, True)
    market_df = pd.DataFrame([{
        "sentiment_score": 0.6,
        "kronos_prob": 0.55,
        "xgboost_prob": np.nan, # NaN to corrupt feature vector
        "close": 1.1000
    }])
    runtime_state = {"wasserstein_state": 0.3}
    raw_faiss_matches = []

    with patch("opt.sentinel.production.sentinel_slow_loop.hot_load_qlib_alpha_registry", return_value={}):
        feature_vector, is_anomaly = compile_sentinel_multi_modal_vector(
            market_df, raw_faiss_matches, runtime_state
        )

    assert feature_vector is None
    assert is_anomaly is True


def test_empty_faiss_matches_defaults():
    # 5. Empty raw_faiss_matches results in 0.5 calibrated score
    market_df = pd.DataFrame([{
        "sentiment_score": 0.6,
        "kronos_prob": 0.55,
        "xgboost_prob": 0.7,
        "close": 1.1000
    }])
    runtime_state = {"wasserstein_state": 0.3}
    raw_faiss_matches = []

    with patch("opt.sentinel.production.sentinel_slow_loop.hot_load_qlib_alpha_registry", return_value={}):
        feature_vector, is_anomaly = compile_sentinel_multi_modal_vector(
            market_df, raw_faiss_matches, runtime_state
        )

    assert is_anomaly is False
    assert feature_vector is not None
    # faiss_similarity_calibrated is index 3 of the base features
    assert pytest.approx(feature_vector[3]) == 0.5
