import sys
from unittest.mock import MagicMock, patch, mock_open

# Mock MetaTrader5 before importing medallion_sizing
sys.modules['MetaTrader5'] = MagicMock()
# Mock xgboost
sys.modules['xgboost'] = MagicMock()

import medallion_sizing
import pytest
import numpy as np

@pytest.fixture
def account_info():
    return {'equity': 10000.0}

@pytest.fixture
def dummy_features():
    return {k: 0.1 for k in medallion_sizing.FEATURE_KEYS}

def test_trust_gate_failed(account_info):
    features = {"trust_gate_failed": True}
    result = medallion_sizing.get_medallion_size("EURUSD", account_info, 0.001, 3, features)
    assert result["trust_gate_failed"] is True
    assert result["calculated_risk_dollars"] == 0.0

def test_zombie_state_blocked(account_info):
    features = {"zombie_state": "ZOMBIE_HOLD"}
    result = medallion_sizing.get_medallion_size("EURUSD", account_info, 0.001, 3, features)
    assert result["zombie_blocked"] is True
    assert result["calculated_risk_dollars"] == 0.0

def test_hcs_too_low(account_info):
    result = medallion_sizing.get_medallion_size("EURUSD", account_info, 0.001, 1)
    assert result["hcs"] == 1
    assert result["calculated_risk_dollars"] == 0.0

@patch('medallion_sizing._get_ml_model')
def test_p_xgb_inference(mock_get_model, account_info, dummy_features):
    mock_model = MagicMock()
    mock_model.predict_proba.return_value = [[0.4, 0.6]]
    mock_get_model.return_value = mock_model

    result = medallion_sizing.get_medallion_size("EURUSD", account_info, 0.01, 3, dummy_features)

    assert result["win_prob"] == 0.6
    # b = 1.5, p = 0.6, q = 0.4
    # f_raw = 0.6 - (0.4 / 1.5) = 0.6 - 0.2666... = 0.3333...
    # default kelly_fraction = 0.25
    # uncertainty_width = 0.0
    # atr = 0.01 -> atr_scalar = 0.01 / 0.01 = 1.0
    # f_kelly = 0.3333... * 0.25 * 1.0 * 1.0 = 0.08333...
    # risk_dollars = 10000 * min(0.08333..., 0.02) = 10000 * 0.02 = 200.0
    assert result["calculated_risk_dollars"] == 200.0

@patch('medallion_sizing._get_ml_model')
def test_kronos_override(mock_get_model, account_info):
    mock_get_model.return_value = None # No XGB

    # Kronos override > 0.65
    result = medallion_sizing.get_medallion_size("EURUSD", account_info, 0.01, 3, kronos_prob=0.7)
    assert result["win_prob"] == 0.7

    # Kronos override < 0.35
    result = medallion_sizing.get_medallion_size("EURUSD", account_info, 0.01, 3, kronos_prob=0.3)
    assert result["win_prob"] == 0.3

@patch('medallion_sizing._get_ml_model')
def test_kronos_blend(mock_get_model, account_info, dummy_features):
    mock_model = MagicMock()
    mock_model.predict_proba.return_value = [[0.5, 0.5]]
    mock_get_model.return_value = mock_model

    # Kronos 0.6 (between 0.35 and 0.65)
    # p = (0.7 * 0.6) + (0.3 * 0.5) = 0.42 + 0.15 = 0.57
    result = medallion_sizing.get_medallion_size("EURUSD", account_info, 0.01, 3, dummy_features, kronos_prob=0.6)
    assert result["win_prob"] == 0.57

def test_p_low_zero_allocation(account_info, dummy_features):
    with patch('medallion_sizing._get_ml_model') as mock_get_model:
        mock_model = MagicMock()
        mock_model.predict_proba.return_value = [[0.6, 0.4]] # p = 0.4
        mock_get_model.return_value = mock_model
        result = medallion_sizing.get_medallion_size("EURUSD", account_info, 0.01, 3, features=dummy_features)
        assert result["win_prob"] == 0.4
        assert result["calculated_risk_dollars"] == 0.0

@patch('os.path.exists')
def test_uncertainty_scaling(mock_exists, account_info, dummy_features):
    mock_exists.return_value = True
    json_data = '{"kelly_fraction": 0.5, "uncertainty_scaling_factor": 2.0}'

    with patch('builtins.open', mock_open(read_data=json_data)):
        with patch('medallion_sizing._get_ml_model') as mock_get_model:
            mock_model = MagicMock()
            mock_model.predict_proba.return_value = [[0.2, 0.8]] # p = 0.8
            mock_get_model.return_value = mock_model

            features = dummy_features.copy()
            features["uncertainty_width"] = 0.2
            # p = 0.8, q = 0.2, b = 1.5
            # f_raw = 0.8 - (0.2 / 1.5) = 0.8 - 0.1333... = 0.6666...
            # base_kelly_fraction = 0.5
            # uncertainty_width = 0.2, scaling_factor = 2.0
            # final_kelly_fraction = 0.5 * max(0.0, 1.0 - (0.2 * 2.0)) = 0.5 * 0.6 = 0.3
            # atr = 0.01 -> scalar = 1.0
            # f_kelly = 0.6666... * 0.3 = 0.2
            # risk_dollars = 10000 * min(0.2, 0.02) = 200.0
            result = medallion_sizing.get_medallion_size("EURUSD", account_info, 0.01, 3, features)
            assert result["win_prob"] == 0.8
            assert result["calculated_risk_dollars"] == 200.0

def test_atr_scaling(account_info, dummy_features):
    with patch('medallion_sizing._get_ml_model') as mock_get_model:
        mock_model = MagicMock()
        mock_model.predict_proba.return_value = [[0.3, 0.7]] # p = 0.7
        mock_get_model.return_value = mock_model

        # atr = 0.005 -> atr_scalar = min(2.0, 0.01 / 0.005) = 2.0
        # p = 0.7, q = 0.3, b = 1.5
        # f_raw = 0.7 - (0.3 / 1.5) = 0.7 - 0.2 = 0.5
        # kelly_fraction = 0.25
        # f_kelly = 0.5 * 0.25 * 1.0 * 2.0 = 0.25
        # risk = 10000 * min(0.25, 0.02) = 200.0
        result = medallion_sizing.get_medallion_size("EURUSD", account_info, 0.005, 3, dummy_features)
        assert result["calculated_risk_dollars"] == 200.0

        # atr = 0.02 -> atr_scalar = 0.01 / 0.02 = 0.5
        # f_kelly = 0.5 * 0.25 * 1.0 * 0.5 = 0.0625
        # risk = 10000 * min(0.0625, 0.02) = 200.0
        result = medallion_sizing.get_medallion_size("EURUSD", account_info, 0.02, 3, dummy_features)
        assert result["calculated_risk_dollars"] == 200.0

        # Case where f_kelly is small
        # p = 0.55, q = 0.45, b = 1.5
        # f_raw = 0.55 - (0.45 / 1.5) = 0.55 - 0.3 = 0.25
        # atr = 0.05 -> atr_scalar = 0.01 / 0.05 = 0.2
        # f_kelly = 0.25 * 0.25 * 1.0 * 0.2 = 0.0125
        # risk = 10000 * min(0.0125, 0.02) = 10000 * 0.0125 = 125.0
        mock_model.predict_proba.return_value = [[0.45, 0.55]]
        result = medallion_sizing.get_medallion_size("EURUSD", account_info, 0.05, 3, dummy_features)
        assert result["calculated_risk_dollars"] == 125.0
