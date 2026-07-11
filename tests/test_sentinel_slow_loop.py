import os
import json
import numpy as np
import pandas as pd
import pytest

from opt.sentinel.production.sentinel_slow_loop import (
    hot_load_qlib_alpha_registry,
    logit,
    compute_decoupled_alpha_vector
)

# --- TESTS FOR hot_load_qlib_alpha_registry ---

def test_hot_load_non_existent_path():
    """Verify that hot_load_qlib_alpha_registry returns an empty dictionary when path doesn't exist."""
    res = hot_load_qlib_alpha_registry("/nonexistent/path/to/registry.json")
    assert res == {}

def test_hot_load_valid_json(tmp_path):
    """Verify that hot_load_qlib_alpha_registry correctly loads a valid JSON file."""
    test_data = {
        "alpha_1": {"formula": "Ref($close, 5)"},
        "alpha_2": {"formula": "Mean($close, 10)"}
    }
    file_path = tmp_path / "alphas_optimized.json"
    with open(file_path, "w") as f:
        json.dump(test_data, f)

    res = hot_load_qlib_alpha_registry(str(file_path))
    assert res == test_data

def test_hot_load_invalid_json(tmp_path):
    """Verify that hot_load_qlib_alpha_registry returns {} and handles exceptions gracefully on malformed JSON."""
    file_path = tmp_path / "alphas_corrupted.json"
    with open(file_path, "w") as f:
        f.write("{invalid_json_here: ")

    res = hot_load_qlib_alpha_registry(str(file_path))
    assert res == {}

def test_hot_load_default_parameter():
    """Verify that calling hot_load_qlib_alpha_registry with no arguments executes and returns a dict."""
    # Since the default path may or may not exist on this environment,
    # the function must run without raising exceptions and return a dict.
    res = hot_load_qlib_alpha_registry()
    assert isinstance(res, dict)


# --- TESTS FOR logit ---

def test_logit_midpoint():
    """Verify logit for p = 0.5 is 0."""
    res = logit(0.5)
    assert pytest.approx(res) == 0.0

def test_logit_clipping_low():
    """Verify that logit clips extremely low values (<= 0) to 1e-5."""
    res_zero = logit(0.0)
    res_neg = logit(-5.0)
    expected = np.log(1e-5 / (1.0 - 1e-5))
    assert pytest.approx(res_zero) == expected
    assert pytest.approx(res_neg) == expected

def test_logit_clipping_high():
    """Verify that logit clips extremely high values (>= 1) to 1.0 - 1e-5."""
    res_one = logit(1.0)
    res_high = logit(10.0)
    expected = np.log((1.0 - 1e-5) / 1e-5)
    assert pytest.approx(res_one) == expected
    assert pytest.approx(res_high) == expected


# --- TESTS FOR compute_decoupled_alpha_vector ---

def test_compute_decoupled_alpha_vector_supported_formulas():
    """Verify compute_decoupled_alpha_vector handles supported formulas correctly and fills missing values."""
    # We need a DataFrame with at least 20 rows to test rolling(20) window
    df = pd.DataFrame({
        "close": [float(i) for i in range(1, 22)]
    })

    registry = {
        "alpha_ref": {"formula": "Ref($close, 5)"},
        "alpha_mean": {"formula": "Mean($close, 10)"},
        "alpha_std": {"formula": "Std($close, 20)"},
        "alpha_delta": {"formula": "Delta($close, 1)"},
    }

    res_df, alpha_features = compute_decoupled_alpha_vector(df.copy(), registry)

    assert set(alpha_features) == {"alpha_ref", "alpha_mean", "alpha_std", "alpha_delta"}

    # Check that columns are added to dataframe and contain valid values (no NaNs due to ffill/bfill)
    for col in alpha_features:
        assert col in res_df.columns
        assert res_df[col].isnull().sum() == 0

    # Manual validation for shift(5): e.g. at index 5, value of close is 6, shifted by 5 should be close[0] = 1.
    # At index 0, the shifted value is NaN which is backfilled with value at index 5 (which is 1.0)
    assert res_df.loc[0, "alpha_ref"] == 1.0
    assert res_df.loc[5, "alpha_ref"] == 1.0
    assert res_df.loc[6, "alpha_ref"] == 2.0

def test_compute_decoupled_alpha_vector_unsupported_formula():
    """Verify that unsupported formulas are skipped and not added to the feature list."""
    df = pd.DataFrame({"close": [1.0, 2.0, 3.0]})
    registry = {
        "alpha_unsupported": {"formula": "UnknownFormula($close)"}
    }
    res_df, alpha_features = compute_decoupled_alpha_vector(df.copy(), registry)
    assert len(alpha_features) == 0
    assert "alpha_unsupported" not in res_df.columns

def test_compute_decoupled_alpha_vector_exception_handling():
    """Verify that compute_decoupled_alpha_vector handles exceptions in formulas gracefully."""
    # If df does not have "close" column, it will raise exception when computing formulas.
    # The function should handle this exception and return original df without features.
    df = pd.DataFrame({"not_close": [1.0, 2.0, 3.0]})
    registry = {
        "alpha_ref": {"formula": "Ref($close, 5)"}
    }
    res_df, alpha_features = compute_decoupled_alpha_vector(df, registry)
    assert len(alpha_features) == 0
    assert "alpha_ref" not in res_df.columns
