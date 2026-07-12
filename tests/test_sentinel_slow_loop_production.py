import os
import json
import numpy as np
import pandas as pd
import pytest
from unittest.mock import patch, mock_open

from opt.sentinel.production.sentinel_slow_loop import (
    logit,
    hot_load_qlib_alpha_registry,
    compute_decoupled_alpha_vector,
    compute_enhanced_faiss_score,
    compile_sentinel_multi_modal_vector,
    WASSERSTEIN_MAX_THRESHOLD
)

# ==========================================
# 1. Tests for logit(p)
# ==========================================

def test_logit_scalar_midpoint():
    # logit(0.5) should be 0.0
    res = logit(0.5)
    assert pytest.approx(res) == 0.0

def test_logit_clipping_bounds():
    # Lower bound clipping check: p=0 should clip to 1e-5
    res_zero = logit(0.0)
    expected_zero = np.log(1e-5 / (1.0 - 1e-5))
    assert pytest.approx(res_zero) == expected_zero

    # Upper bound clipping check: p=1 should clip to 1.0 - 1e-5
    res_one = logit(1.0)
    expected_one = np.log((1.0 - 1e-5) / 1e-5)
    assert pytest.approx(res_one) == expected_one

def test_logit_vectorized():
    p_arr = np.array([0.0, 0.5, 1.0])
    res_arr = logit(p_arr)
    expected_zero = np.log(1e-5 / (1.0 - 1e-5))
    expected_one = np.log((1.0 - 1e-5) / 1e-5)
    assert pytest.approx(res_arr[0]) == expected_zero
    assert pytest.approx(res_arr[1]) == 0.0
    assert pytest.approx(res_arr[2]) == expected_one


# ==========================================
# 2. Tests for hot_load_qlib_alpha_registry
# ==========================================

def test_hot_load_registry_path_not_exists():
    # Using a path that clearly does not exist
    res = hot_load_qlib_alpha_registry("/nonexistent/path/to/registry.json")
    assert res == {}

def test_hot_load_registry_happy_path(tmp_path):
    registry_file = tmp_path / "alphas.json"
    dummy_data = {
        "alpha_01": {"formula": "Ref($close, 5)"},
        "alpha_02": {"formula": "Mean($close, 10)"}
    }
    registry_file.write_text(json.dumps(dummy_data))

    res = hot_load_qlib_alpha_registry(str(registry_file))
    assert res == dummy_data

def test_hot_load_registry_invalid_json(tmp_path):
    # Error path test: Malformed JSON structure
    registry_file = tmp_path / "malformed.json"
    registry_file.write_text("{malformed json: ")

    res = hot_load_qlib_alpha_registry(str(registry_file))
    assert res == {}

def test_hot_load_registry_permission_exception(tmp_path):
    # Error path test: Simulating generic OS exception using mock on open
    registry_file = tmp_path / "permission_error.json"
    registry_file.write_text("{}")

    with patch("builtins.open", mock_open()) as mock_file:
        mock_file.side_effect = PermissionError("Access Denied")
        res = hot_load_qlib_alpha_registry(str(registry_file))
        assert res == {}


# ==========================================
# 3. Tests for compute_decoupled_alpha_vector
# ==========================================

def test_compute_decoupled_alpha_vector_happy_path():
    # Setup standard DataFrame withclose column
    np.random.seed(42)
    df = pd.DataFrame({
        "close": np.random.normal(100, 2, 30)
    })

    registry = {
        "alpha_ref": {"formula": "Ref($close, 5)"},
        "alpha_mean": {"formula": "Mean($close, 10)"},
        "alpha_std": {"formula": "Std($close, 20)"},
        "alpha_delta": {"formula": "Delta($close, 1)"},
        "alpha_unsupported": {"formula": "UnsupportedFormula($close)"}
    }

    out_df, alpha_features = compute_decoupled_alpha_vector(df.copy(), registry)

    # Assert features identified and added
    assert "alpha_ref" in alpha_features
    assert "alpha_mean" in alpha_features
    assert "alpha_std" in alpha_features
    assert "alpha_delta" in alpha_features
    assert "alpha_unsupported" not in alpha_features

    # Check that columns were created in out_df and are non-empty
    assert "alpha_ref" in out_df.columns
    assert "alpha_mean" in out_df.columns
    assert "alpha_std" in out_df.columns
    assert "alpha_delta" in out_df.columns

    # Confirm no NaN remaining after ffill/bfill
    assert out_df["alpha_ref"].isna().sum() == 0
    assert out_df["alpha_mean"].isna().sum() == 0
    assert out_df["alpha_std"].isna().sum() == 0
    assert out_df["alpha_delta"].isna().sum() == 0

def test_compute_decoupled_alpha_vector_missing_close_exception():
    # Error path test: df missing "close" triggers exceptions handled by try-except block
    df = pd.DataFrame({
        "open": [1.1, 1.2, 1.3]
    })
    registry = {
        "alpha_ref": {"formula": "Ref($close, 5)"}
    }

    # Should cleanly handle the exception (KeyError on "close") and return empty features
    out_df, alpha_features = compute_decoupled_alpha_vector(df.copy(), registry)
    assert alpha_features == []
    assert "alpha_ref" not in out_df.columns


# ==========================================
# 4. Tests for compute_enhanced_faiss_score
# ==========================================

def test_compute_enhanced_faiss_score_empty():
    res = compute_enhanced_faiss_score([], 0.4)
    assert res == 0.5

def test_compute_enhanced_faiss_score_math():
    raw_faiss_matches = [
        {"similarity": 0.8, "delta_t_bars": 10, "historic_wasserstein": 0.3},
        {"similarity": 0.9, "delta_t_bars": 50, "historic_wasserstein": 0.5}
    ]
    curr_wasserstein = 0.4

    # Manual calculation
    # Match 1:
    # w_time_1 = exp(-0.002 * 10) = exp(-0.02) = 0.98019867
    # w_regime_1 = 1.0 / (1.0 + abs(0.3 - 0.4)) = 1.0 / 1.1 = 0.9090909
    # combined_1 = w_time_1 * w_regime_1 = 0.8910897
    # Match 2:
    # w_time_2 = exp(-0.002 * 50) = exp(-0.1) = 0.9048374
    # w_regime_2 = 1.0 / (1.0 + abs(0.5 - 0.4)) = 1.0 / 1.1 = 0.9090909
    # combined_2 = w_time_2 * w_regime_2 = 0.82257946

    # score_num = 0.8 * combined_1 + 0.9 * combined_2
    # total_weight = combined_1 + combined_2
    # expected_score = score_num / total_weight

    w_time_1 = np.exp(-0.02)
    w_regime_1 = 1.0 / 1.1
    combined_1 = w_time_1 * w_regime_1

    w_time_2 = np.exp(-0.1)
    w_regime_2 = 1.0 / 1.1
    combined_2 = w_time_2 * w_regime_2

    expected = (0.8 * combined_1 + 0.9 * combined_2) / (combined_1 + combined_2)

    res = compute_enhanced_faiss_score(raw_faiss_matches, curr_wasserstein)
    assert pytest.approx(res) == expected


# ==========================================
# 5. Tests for compile_sentinel_multi_modal_vector
# ==========================================

def test_compile_sentinel_multi_modal_vector_trust_gate_veto():
    market_df = pd.DataFrame()
    raw_faiss_matches = []
    runtime_state = {"wasserstein_state": 0.7} # Exceeds threshold (0.65)

    features, anomaly = compile_sentinel_multi_modal_vector(market_df, raw_faiss_matches, runtime_state)
    assert features is None
    assert anomaly is True

def test_compile_sentinel_multi_modal_vector_happy_path(tmp_path):
    market_df = pd.DataFrame({
        "close": [10.0] * 30,
        "sentiment_score": [0.6] * 30,
        "kronos_prob": [0.7] * 30,
        "xgboost_prob": [0.55] * 30
    })

    raw_faiss_matches = [
        {"similarity": 0.8, "delta_t_bars": 5, "historic_wasserstein": 0.2}
    ]

    runtime_state = {"wasserstein_state": 0.3}

    # Mocking qlib registry file loading to return a valid registry dict
    dummy_registry = {
        "alpha_ref": {"formula": "Ref($close, 5)"}
    }

    with patch("opt.sentinel.production.sentinel_slow_loop.hot_load_qlib_alpha_registry") as mock_reg:
        mock_reg.return_value = dummy_registry

        features, anomaly = compile_sentinel_multi_modal_vector(market_df, raw_faiss_matches, runtime_state)

        assert anomaly is False
        assert features is not None
        # Base features size is 4 + 1 dynamic alpha = 5
        assert len(features) == 5

        # Verify columns added to DataFrame
        assert "sentiment_divergence_delta" in market_df.columns
        assert "faiss_similarity_calibrated" in market_df.columns
        assert "alpha_ref" in market_df.columns

def test_compile_sentinel_multi_modal_vector_nan_inf_exception():
    # Error path test: dataframe holds NaN/Inf values, violating np.isfinite check
    market_df = pd.DataFrame({
        "close": [10.0] * 30,
        "sentiment_score": [np.nan] * 30, # NaN value to trigger check
        "kronos_prob": [0.7] * 30,
        "xgboost_prob": [0.55] * 30
    })

    raw_faiss_matches = []
    runtime_state = {"wasserstein_state": 0.3}

    with patch("opt.sentinel.production.sentinel_slow_loop.hot_load_qlib_alpha_registry", return_value={}):
        features, anomaly = compile_sentinel_multi_modal_vector(market_df, raw_faiss_matches, runtime_state)
        assert features is None
        assert anomaly is True
