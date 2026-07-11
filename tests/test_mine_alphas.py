import sys
from unittest.mock import MagicMock, patch
import pandas as pd
import numpy as np
import pytest

# Mock qlib and qlib.data before importing the file under test
mock_qlib = MagicMock()
sys.modules['qlib'] = mock_qlib
sys.modules['qlib.data'] = mock_qlib.data

# Now import the target functions
from opt.sentinel.research.mine_alphas import (
    initialize_offline_factory,
    evaluate_formulaic_candidate
)

def test_initialize_offline_factory():
    # Reset mock_qlib to clear previous calls
    mock_qlib.reset_mock()

    # Run the function
    initialize_offline_factory()

    # Assert qlib.init was called with correct parameters
    mock_qlib.init.assert_called_once_with(
        provider_uri="/app/data/qlib_bin",
        region="us"
    )

def test_initialize_offline_factory_exception():
    # Reset mock_qlib
    mock_qlib.reset_mock()

    # Mock qlib.init to raise an exception
    mock_qlib.init.side_effect = ValueError("Initialization failed")

    # Verify that the exception propagates
    with pytest.raises(ValueError, match="Initialization failed"):
        initialize_offline_factory()

def test_evaluate_formulaic_candidate_not_enough_data():
    # Reset the D mock
    mock_qlib.data.D.reset_mock()

    # D.instruments('all') should return some instrument list
    mock_qlib.data.D.instruments.return_value = ["AAPL", "MSFT"]

    # D.features should return DataFrames of length less than 500 to trigger valid_mask.sum() < 500
    df_feature = pd.DataFrame({"feature": [1.0] * 100})
    df_returns = pd.DataFrame({"return": [0.02] * 100})
    mock_qlib.data.D.features.side_effect = [df_feature, df_returns]

    ic_score = evaluate_formulaic_candidate("Ref($close, 5)")
    assert ic_score == 0.0

def test_evaluate_formulaic_candidate_success():
    # Reset the D mock
    mock_qlib.data.D.reset_mock()

    # D.instruments('all')
    mock_qlib.data.D.instruments.return_value = ["AAPL", "MSFT"]

    # We want a valid_mask with sum >= 500. Let's create data of length 600.
    np.random.seed(42)
    feature_vals = np.random.randn(600)
    returns_vals = feature_vals * 0.5 + np.random.randn(600) * 0.5

    df_feature = pd.DataFrame({"feature": feature_vals})
    df_returns = pd.DataFrame({"return": returns_vals})

    # Set side_effect to return the feature dataframe first, and returns dataframe second
    mock_qlib.data.D.features.side_effect = [df_feature, df_returns]

    ic_score = evaluate_formulaic_candidate("Ref($close, 5)")

    # Correlation between feature_vals and returns_vals
    expected_corr = pd.Series(feature_vals).corr(pd.Series(returns_vals))
    assert pytest.approx(ic_score, abs=1e-4) == expected_corr
    assert ic_score != 0.0

def test_evaluate_formulaic_candidate_exception_handling():
    # Reset mock
    mock_qlib.data.D.reset_mock()

    # Force D.instruments to raise an error
    mock_qlib.data.D.instruments.side_effect = Exception("Database error")

    # Should catch the exception and return 0.0 gracefully
    ic_score = evaluate_formulaic_candidate("Ref($close, 5)")
    assert ic_score == 0.0
