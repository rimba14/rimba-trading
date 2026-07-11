import sys
import os
import types
from unittest.mock import MagicMock

# 1. Dynamically mock qlib and its submodules before importing mine_alphas
mock_qlib = MagicMock()
mock_D = MagicMock()

sys.modules['qlib'] = mock_qlib

qlib_data_module = types.ModuleType('qlib.data')
qlib_data_module.D = mock_D
sys.modules['qlib.data'] = qlib_data_module

import pytest
import pandas as pd
import numpy as np

# Now import the target function
from opt.sentinel.research.mine_alphas import evaluate_formulaic_candidate

def test_evaluate_formulaic_candidate_happy_path():
    """
    Test the happy path:
    - 600 valid overlapping data points (>= 500 requirement)
    - Returns a valid computed IC (Information Coefficient) value
    """
    mock_D.reset_mock()

    mock_D.instruments.return_value = ['AAPL', 'MSFT']

    # Generate mock features and returns DataFrames
    # Needs to overlap on at least 500 not-NaN rows
    dates = pd.date_range("2024-01-01", periods=600)

    # feature_series DataFrame with 1 column
    feature_series = pd.DataFrame(data=np.linspace(1, 10, 600), index=dates, columns=['formula'])
    # forward_returns DataFrame with 1 column
    # Positive correlation to yield non-zero IC
    forward_returns = pd.DataFrame(data=np.linspace(1, 10, 600) + np.random.normal(0, 0.1, 600), index=dates, columns=['returns'])

    mock_D.features.side_effect = [feature_series, forward_returns]

    ic = evaluate_formulaic_candidate("Ref($close, 5)", "2024-01-01", "2026-05-01")

    # Assert D.instruments was called with 'all'
    mock_D.instruments.assert_called_once_with('all')

    # Assert D.features was called twice with correct parameters
    assert mock_D.features.call_count == 2

    # Assert IC is a float and is reasonably close to 1.0 (since data is highly correlated)
    assert isinstance(ic, float)
    assert 0.8 < ic <= 1.0


def test_evaluate_formulaic_candidate_low_sample_count():
    """
    Test scenario where valid overlapping sample count is less than 500.
    Should return 0.0.
    """
    mock_D.reset_mock()
    mock_D.instruments.return_value = ['AAPL', 'MSFT']

    dates = pd.date_range("2024-01-01", periods=450) # Less than 500
    feature_series = pd.DataFrame(data=np.linspace(1, 10, 450), index=dates, columns=['formula'])
    forward_returns = pd.DataFrame(data=np.linspace(1, 10, 450), index=dates, columns=['returns'])

    mock_D.features.side_effect = [feature_series, forward_returns]

    ic = evaluate_formulaic_candidate("Ref($close, 5)", "2024-01-01", "2026-05-01")

    assert ic == 0.0


def test_evaluate_formulaic_candidate_nan_ic():
    """
    Test scenario where correlation calculation results in NaN (e.g. constant series / zero variance).
    Should return 0.0.
    """
    mock_D.reset_mock()
    mock_D.instruments.return_value = ['AAPL', 'MSFT']

    dates = pd.date_range("2024-01-01", periods=600)
    # Constant data results in zero variance -> NaN correlation
    feature_series = pd.DataFrame(data=np.ones(600), index=dates, columns=['formula'])
    forward_returns = pd.DataFrame(data=np.linspace(1, 10, 600), index=dates, columns=['returns'])

    mock_D.features.side_effect = [feature_series, forward_returns]

    ic = evaluate_formulaic_candidate("Ref($close, 5)", "2024-01-01", "2026-05-01")

    assert ic == 0.0


def test_evaluate_formulaic_candidate_exception_handling():
    """
    Test scenario where Qlib raises an exception.
    Should be gracefully caught and return 0.0.
    """
    mock_D.reset_mock()
    mock_D.instruments.side_effect = Exception("Database connection failure")

    ic = evaluate_formulaic_candidate("Ref($close, 5)", "2024-01-01", "2026-05-01")

    assert ic == 0.0
