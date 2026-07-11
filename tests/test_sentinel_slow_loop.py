import pytest
import pandas as pd
import numpy as np
import os
import json
from opt.sentinel.production.sentinel_slow_loop import (
    compute_decoupled_alpha_vector,
    logit,
    hot_load_qlib_alpha_registry
)

def test_compute_decoupled_alpha_vector_ref():
    df = pd.DataFrame({"close": [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0]})
    registry = {
        "alpha_ref": {"formula": "Ref($close, 5)"}
    }
    df_out, features = compute_decoupled_alpha_vector(df.copy(), registry)

    assert features == ["alpha_ref"]
    assert "alpha_ref" in df_out.columns
    # Indices 0 to 4 should be backfilled with the value at index 5 (which shifted close at 0: 10.0)
    expected = [10.0, 10.0, 10.0, 10.0, 10.0, 10.0, 20.0, 30.0, 40.0, 50.0]
    assert df_out["alpha_ref"].tolist() == expected

def test_compute_decoupled_alpha_vector_mean():
    df = pd.DataFrame({"close": [float(i) for i in range(1, 16)]}) # 1 to 15
    registry = {
        "alpha_mean": {"formula": "Mean($close, 10)"}
    }
    df_out, features = compute_decoupled_alpha_vector(df.copy(), registry)

    assert features == ["alpha_mean"]
    assert "alpha_mean" in df_out.columns
    # Rolling mean with window=10.
    # Elements 0 to 8 will be bfilled with mean of 0 to 9, which is 5.5
    # Element 9 is 5.5, Element 10 is 6.5, etc.
    val_at_9 = sum(range(1, 11)) / 10.0
    assert pytest.approx(df_out["alpha_mean"].iloc[0]) == val_at_9
    assert pytest.approx(df_out["alpha_mean"].iloc[8]) == val_at_9
    assert pytest.approx(df_out["alpha_mean"].iloc[9]) == val_at_9
    assert pytest.approx(df_out["alpha_mean"].iloc[10]) == 6.5

def test_compute_decoupled_alpha_vector_std():
    df = pd.DataFrame({"close": [float(i) for i in range(1, 26)]}) # 1 to 25
    registry = {
        "alpha_std": {"formula": "Std($close, 20)"}
    }
    df_out, features = compute_decoupled_alpha_vector(df.copy(), registry)

    assert features == ["alpha_std"]
    assert "alpha_std" in df_out.columns
    # Std dev of rolling window 20
    # First 18 values will be bfilled with standard deviation at index 19 (1 to 20 std)
    expected_std = pd.Series(range(1, 21)).std()
    assert pytest.approx(df_out["alpha_std"].iloc[0]) == expected_std
    assert pytest.approx(df_out["alpha_std"].iloc[19]) == expected_std

def test_compute_decoupled_alpha_vector_delta():
    df = pd.DataFrame({"close": [10.0, 12.0, 15.0, 14.0, 18.0]})
    registry = {
        "alpha_delta": {"formula": "Delta($close, 1)"}
    }
    df_out, features = compute_decoupled_alpha_vector(df.copy(), registry)

    assert features == ["alpha_delta"]
    assert "alpha_delta" in df_out.columns
    # Expected diffs: [NaN, 2.0, 3.0, -1.0, 4.0]
    # After bfill/ffill: [2.0, 2.0, 3.0, -1.0, 4.0]
    expected = [2.0, 2.0, 3.0, -1.0, 4.0]
    assert df_out["alpha_delta"].tolist() == expected

def test_compute_decoupled_alpha_vector_unsupported():
    df = pd.DataFrame({"close": [10.0, 20.0]})
    registry = {
        "alpha_unsupported": {"formula": "UnsupportedFormula($close)"}
    }
    df_out, features = compute_decoupled_alpha_vector(df.copy(), registry)

    assert features == []
    assert "alpha_unsupported" not in df_out.columns

def test_compute_decoupled_alpha_vector_exception():
    # DataFrame lacks "close" column
    df = pd.DataFrame({"open": [10.0, 20.0]})
    registry = {
        "alpha_ref": {"formula": "Ref($close, 5)"}
    }
    # It should not raise an error, but just continue/skip because of try-except block
    df_out, features = compute_decoupled_alpha_vector(df.copy(), registry)

    assert features == []
    assert "alpha_ref" not in df_out.columns

def test_logit():
    # Test midpoint
    assert pytest.approx(logit(0.5)) == 0.0

    # Test boundary clipping for low p
    expected_low = np.log(1e-5 / (1.0 - 1e-5))
    assert pytest.approx(logit(0.0)) == expected_low
    assert pytest.approx(logit(-5.0)) == expected_low
    assert pytest.approx(logit(1e-5)) == expected_low
    assert pytest.approx(logit(1e-6)) == expected_low

    # Test boundary clipping for high p
    expected_high = np.log((1.0 - 1e-5) / 1e-5)
    assert pytest.approx(logit(1.0)) == expected_high
    assert pytest.approx(logit(2.0)) == expected_high
    assert pytest.approx(logit(1.0 - 1e-5)) == expected_high
    assert pytest.approx(logit(0.999999)) == expected_high

def test_hot_load_qlib_alpha_registry_nonexistent():
    # Nonexistent path
    assert hot_load_qlib_alpha_registry("/path/to/nowhere/nonexistent.json") == {}

def test_hot_load_qlib_alpha_registry_invalid_json(tmp_path):
    # File exists but is corrupt/invalid JSON
    file_path = tmp_path / "corrupt.json"
    file_path.write_text("invalid json content {")
    assert hot_load_qlib_alpha_registry(str(file_path)) == {}

def test_hot_load_qlib_alpha_registry_valid_json(tmp_path):
    # File is valid JSON
    file_path = tmp_path / "valid.json"
    data = {"alpha_1": {"formula": "Ref($close, 5)"}}
    file_path.write_text(json.dumps(data))
    assert hot_load_qlib_alpha_registry(str(file_path)) == data
