import os
import json
import pytest
import pandas as pd
import numpy as np
from unittest.mock import patch, mock_open

from opt.sentinel.production.sentinel_slow_loop import (
    hot_load_qlib_alpha_registry,
    compute_decoupled_alpha_vector
)

# ==============================================================================
# TESTS FOR hot_load_qlib_alpha_registry
# ==============================================================================

def test_hot_load_qlib_alpha_registry_not_exist():
    """Verify that hot_load_qlib_alpha_registry returns empty dict if file doesn't exist."""
    with patch("os.path.exists", return_value=False):
        result = hot_load_qlib_alpha_registry("/fake/path/alphas.json")
        assert result == {}


def test_hot_load_qlib_alpha_registry_happy_path():
    """Verify that hot_load_qlib_alpha_registry successfully reads and parses a valid JSON file."""
    fake_data = {
        "ALPHA_1": {"formula": "Ref($close, 5)"},
        "ALPHA_2": {"formula": "Mean($close, 10)"}
    }
    mock_file_content = json.dumps(fake_data)

    with patch("os.path.exists", return_value=True), \
         patch("builtins.open", mock_open(read_data=mock_file_content)):
        result = hot_load_qlib_alpha_registry("/fake/path/alphas.json")
        assert result == fake_data


def test_hot_load_qlib_alpha_registry_file_error():
    """Verify that hot_load_qlib_alpha_registry handles file opening/reading exceptions gracefully."""
    with patch("os.path.exists", return_value=True), \
         patch("builtins.open", side_effect=PermissionError("Mocked permission error")):
        result = hot_load_qlib_alpha_registry("/fake/path/alphas.json")
        assert result == {}


def test_hot_load_qlib_alpha_registry_json_error():
    """Verify that hot_load_qlib_alpha_registry handles invalid JSON parsing exceptions gracefully."""
    invalid_json_content = "{invalid_json_format}"

    with patch("os.path.exists", return_value=True), \
         patch("builtins.open", mock_open(read_data=invalid_json_content)):
        result = hot_load_qlib_alpha_registry("/fake/path/alphas.json")
        assert result == {}


# ==============================================================================
# TESTS FOR compute_decoupled_alpha_vector
# ==============================================================================

def test_compute_decoupled_alpha_vector_happy_path():
    """Verify compute_decoupled_alpha_vector successfully computes all valid alpha formulas."""
    # Setup dataframe with enough data
    np.random.seed(42)
    data = {
        "close": np.random.randn(30).cumsum() + 100.0
    }
    df = pd.DataFrame(data)

    registry = {
        "alpha_ref": {"formula": "Ref($close, 5)"},
        "alpha_mean": {"formula": "Mean($close, 10)"},
        "alpha_std": {"formula": "Std($close, 20)"},
        "alpha_delta": {"formula": "Delta($close, 1)"},
    }

    out_df, alpha_features = compute_decoupled_alpha_vector(df.copy(), registry)

    assert "alpha_ref" in alpha_features
    assert "alpha_mean" in alpha_features
    assert "alpha_std" in alpha_features
    assert "alpha_delta" in alpha_features

    assert "alpha_ref" in out_df.columns
    assert "alpha_mean" in out_df.columns
    assert "alpha_std" in out_df.columns
    assert "alpha_delta" in out_df.columns

    # Check shift works correctly
    pd.testing.assert_series_equal(
        out_df["alpha_ref"],
        df["close"].shift(5).ffill().bfill(),
        obj="alpha_ref",
        check_names=False
    )


def test_compute_decoupled_alpha_vector_unsupported_formulas():
    """Verify compute_decoupled_alpha_vector ignores formulas that do not match templates."""
    df = pd.DataFrame({"close": [10.0, 11.0, 12.0]})

    registry = {
        "unsupported_1": {"formula": "UnknownFormula($close)"},
        "unsupported_2": {"formula": "AnotherFormula($close, 100)"},
    }

    out_df, alpha_features = compute_decoupled_alpha_vector(df.copy(), registry)
    assert len(alpha_features) == 0
    assert "unsupported_1" not in out_df.columns
    assert "unsupported_2" not in out_df.columns


def test_compute_decoupled_alpha_vector_error_continues():
    """Verify compute_decoupled_alpha_vector continues processing when one formula fails."""
    # Custom DataFrame subclass to trigger an exception on __setitem__ specifically for a given key
    class FaultyDataFrame(pd.DataFrame):
        def __setitem__(self, key, value):
            if key == "alpha_faulty":
                raise ValueError("Simulated computation/setting error")
            super().__setitem__(key, value)

    df = FaultyDataFrame({"close": np.random.randn(30).cumsum() + 100.0})

    registry = {
        "alpha_faulty": {"formula": "Ref($close, 5)"},  # This will fail during setting
        "alpha_success": {"formula": "Mean($close, 10)"}  # This should succeed
    }

    out_df, alpha_features = compute_decoupled_alpha_vector(df, registry)

    # alpha_faulty must be skipped (due to Exception handling)
    assert "alpha_faulty" not in alpha_features
    assert "alpha_faulty" not in out_df.columns

    # alpha_success must be completed successfully and added to features list
    assert "alpha_success" in alpha_features
    assert "alpha_success" in out_df.columns

    # Check result of alpha_success matches expected rolling mean
    expected_mean = df["close"].rolling(window=10).mean().ffill().bfill()
    pd.testing.assert_series_equal(
        out_df["alpha_success"],
        expected_mean,
        obj="alpha_success",
        check_names=False
    )
