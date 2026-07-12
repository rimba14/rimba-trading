import sys
import types
from unittest.mock import MagicMock, mock_open, patch

# Create mock module objects for qlib and qlib.data
mock_qlib = MagicMock()
mock_D = MagicMock()

# Ensure they are present in sys.modules before any imports
sys.modules["qlib"] = mock_qlib

qlib_data = types.ModuleType("qlib.data")
qlib_data.D = mock_D
sys.modules["qlib.data"] = qlib_data

# Import functions to test after mocking qlib
from opt.sentinel.research.mine_alphas import (
    initialize_offline_factory,
    evaluate_formulaic_candidate,
    run_alpha_generation_epoch,
)
import pytest
import pandas as pd
import numpy as np


def test_initialize_offline_factory():
    """Verify that initialize_offline_factory calls qlib.init with exact parameters."""
    mock_qlib.reset_mock()
    initialize_offline_factory()
    mock_qlib.init.assert_called_once_with(provider_uri="/app/data/qlib_bin", region="us")


def test_evaluate_formulaic_candidate_happy_path():
    """Verify happy path calculation of Information Coefficient (IC) returns expected float."""
    mock_D.reset_mock()
    mock_D.instruments.return_value = ["SH600000"]

    np.random.seed(42)
    feature_data = np.random.randn(600, 1)
    returns_data = feature_data * 0.5 + np.random.randn(600, 1) * 0.5

    df_features = pd.DataFrame(feature_data)
    df_returns = pd.DataFrame(returns_data)

    mock_D.features.side_effect = [df_features, df_returns]

    ic_score = evaluate_formulaic_candidate("Ref($close, 5)")

    assert isinstance(ic_score, float)
    assert ic_score > 0.0
    mock_D.instruments.assert_called_once_with("all")
    assert mock_D.features.call_count == 2


def test_evaluate_formulaic_candidate_low_sample_count():
    """Verify boundary condition where valid samples < 500 returns 0.0."""
    mock_D.reset_mock()
    mock_D.instruments.return_value = ["SH600000"]

    df_features = pd.DataFrame(np.random.randn(400, 1))
    df_returns = pd.DataFrame(np.random.randn(400, 1))

    mock_D.features.side_effect = [df_features, df_returns]

    ic_score = evaluate_formulaic_candidate("Ref($close, 5)")
    assert ic_score == 0.0


def test_evaluate_formulaic_candidate_nan_variance():
    """Verify constant features resulting in NaN correlation returns 0.0."""
    mock_D.reset_mock()
    mock_D.instruments.return_value = ["SH600000"]

    df_features = pd.DataFrame(np.ones((600, 1)))
    df_returns = pd.DataFrame(np.random.randn(600, 1))

    mock_D.features.side_effect = [df_features, df_returns]

    ic_score = evaluate_formulaic_candidate("Ref($close, 5)")
    assert ic_score == 0.0


def test_evaluate_formulaic_candidate_instruments_exception():
    """Verify that exception in D.instruments returns 0.0 without crash."""
    mock_D.reset_mock()
    mock_D.instruments.side_effect = Exception("Failed to query instruments database")

    ic_score = evaluate_formulaic_candidate("Ref($close, 5)")
    assert ic_score == 0.0


def test_evaluate_formulaic_candidate_features_exception():
    """Verify that exception in D.features returns 0.0 without crash."""
    mock_D.reset_mock()
    mock_D.instruments.return_value = ["SH600000"]
    mock_D.features.side_effect = Exception("Failed to compute formula features")

    ic_score = evaluate_formulaic_candidate("Ref($close, 5)")
    assert ic_score == 0.0


def test_evaluate_formulaic_candidate_pandas_index_error():
    """Verify that any pandas ValueError/IndexError inside calculations returns 0.0."""
    mock_D.reset_mock()
    mock_D.instruments.return_value = ["SH600000"]

    df_features = pd.DataFrame()
    df_returns = pd.DataFrame()

    mock_D.features.side_effect = [df_features, df_returns]

    ic_score = evaluate_formulaic_candidate("Ref($close, 5)")
    assert ic_score == 0.0


@patch("opt.sentinel.research.mine_alphas.evaluate_formulaic_candidate")
@patch("os.rename")
@patch("builtins.open", new_callable=mock_open)
def test_run_alpha_generation_epoch(mock_file_open, mock_os_rename, mock_evaluate_candidate):
    """Verify that run_alpha_generation_epoch runs correct formulas and writes to file atomically."""
    mock_qlib.reset_mock()

    scores = [0.01] * 20
    scores[3] = 0.06
    scores[8] = -0.05
    mock_evaluate_candidate.side_effect = scores

    run_alpha_generation_epoch()

    mock_qlib.init.assert_called_once()
    assert mock_evaluate_candidate.call_count == 20

    mock_file_open.assert_called_once_with("/app/registry/alphas_optimized.json.tmp", "w")
    mock_os_rename.assert_called_once_with(
        "/app/registry/alphas_optimized.json.tmp",
        "/app/registry/alphas_optimized.json"
    )

    handle = mock_file_open()
    written_data = "".join(call.args[0] for call in handle.write.call_args_list)
    import json
    parsed_registry = json.loads(written_data)

    assert len(parsed_registry) == 2
    assert "QLIB_ALPHA_001" in parsed_registry
    assert "QLIB_ALPHA_002" in parsed_registry

    alpha_1 = parsed_registry["QLIB_ALPHA_001"]
    assert alpha_1["ic"] == 0.06
    assert isinstance(alpha_1["weight"], float)

    alpha_2 = parsed_registry["QLIB_ALPHA_002"]
    assert alpha_2["ic"] == -0.05
    assert isinstance(alpha_2["weight"], float)
