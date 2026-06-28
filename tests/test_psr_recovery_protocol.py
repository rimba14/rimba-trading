import json
import os
import sys
import pytest
import pandas as pd
import numpy as np
import subprocess
from unittest.mock import MagicMock, mock_open, patch

# Mock modules before importing the protocol
mock_git_arctic = MagicMock()
mock_utils = MagicMock()
sys.modules['git_arctic'] = mock_git_arctic
sys.modules['gitagent_utils'] = mock_utils

import psr_recovery_protocol

@pytest.fixture
def mock_dependencies(mocker):
    # Reset mocks
    mock_git_arctic.reset_mock()
    mock_utils.reset_mock()

    # Mock dataset path existence
    mocker.patch("os.path.exists", side_effect=lambda x: True if "rsi_trade_dataset.json" in x or "pending_diagnostics" in x else False)

    # Mock dataset loading
    mock_data = {
        "trades": [
            {"features": {k: 0.6 for k in psr_recovery_protocol.FEATURE_KEYS}, "outcome": 1},
            {"features": {k: 0.4 for k in psr_recovery_protocol.FEATURE_KEYS}, "outcome": -1}
        ] * 10
    }
    mocker.patch("builtins.open", mock_open(read_data=json.dumps(mock_data)))

    # Mock XGBoost
    mock_xgb = mocker.patch("psr_recovery_protocol.xgb.XGBClassifier")
    mock_model = MagicMock()
    mock_xgb.return_value = mock_model
    # Fix: model.predict should return an array matching the input length
    mock_model.predict.side_effect = lambda X: np.random.randint(0, 2, size=len(X))

    # Mock utils.calculate_psr
    mock_utils.calculate_psr.return_value = 0.98

    # Mock ArcticDB
    mock_store = MagicMock()
    mock_git_arctic.get_arctic.return_value = mock_store
    mock_store.list_libraries.return_value = []
    mock_lib = MagicMock()
    mock_store.__getitem__.return_value = mock_lib

    # Mock OS operations
    mocker.patch("os.listdir", return_value=["psr_fail_ticket_1.json", "some_other_file.txt"])
    mocker.patch("os.remove")

    # Mock Subprocess
    mock_run = mocker.patch("subprocess.run")
    mock_popen = mocker.patch("subprocess.Popen")

    return {
        "xgb": mock_xgb,
        "model": mock_model,
        "arctic_store": mock_store,
        "arctic_lib": mock_lib,
        "subprocess_run": mock_run,
        "subprocess_popen": mock_popen
    }

def test_run_recovery_full_path(mock_dependencies):
    psr_recovery_protocol.run_recovery()

    # Verify parameter sweep was called (XGB fit)
    assert mock_dependencies["model"].fit.called

    # Verify ArcticDB update
    mock_dependencies["arctic_store"].create_library.assert_called_with('global_hyperparameters')
    assert mock_dependencies["arctic_lib"].write.called

    # Verify cleanup
    psr_recovery_protocol.os.remove.assert_called()

    # Verify service restart
    assert mock_dependencies["subprocess_run"].call_count == 2
    assert mock_dependencies["subprocess_popen"].call_count == 2

def test_run_recovery_low_dsr(mock_dependencies, mocker):
    # Force low PSR/DSR
    mock_utils.calculate_psr.return_value = 0.5

    psr_recovery_protocol.run_recovery()

    # Verify ArcticDB was NOT updated
    assert not mock_dependencies["arctic_lib"].write.called

    # Verify service restart was NOT called
    assert mock_dependencies["subprocess_run"].call_count == 0
    assert mock_dependencies["subprocess_popen"].call_count == 0

def test_run_recovery_no_dataset(mock_dependencies, mocker):
    mocker.patch("os.path.exists", return_value=False)

    # Should return early
    psr_recovery_protocol.run_recovery()

    # Verify nothing else happened
    assert not mock_git_arctic.get_arctic.called
