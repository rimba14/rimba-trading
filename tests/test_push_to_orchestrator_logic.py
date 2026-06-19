import unittest
from unittest.mock import patch, MagicMock, mock_open
import os
import json
import time
from pathlib import Path

# Mocking before import to avoid side effects of sentinel_slow_loop top-level code
import sys

# Comprehensive mocks for dependencies
mock_modules = [
    'torch', 'MetaTrader5', 'arcticdb', 'xgboost', 'shap', 'statsmodels',
    'statsmodels.tsa.stattools', 'statsmodels.tsa.seasonal', 'mt5_bridge',
    'dynamic_instrument_router', 'git_arctic', 'wasserstein_regime_cluster',
    'gitagent_sigproc', 'kronos_bridge', 'rl_agents', 'rl_agents.oxford_ddqn',
    'timesfm_bridge', 'gitagent_utils', 'gitagent_bars', 'gitagent_memory',
    'feature_engineering', 'gitagent_mixts', 'alpha_combiner', 'gitagent_hmm',
    'gitagent_elo_registry', 'agent_quarantine', 'dotenv', 'tenacity',
    'numpy', 'pandas', 'scipy', 'scipy.stats', 'pytz', 'fastapi', 'uvicorn',
    'pydantic', 'requests', 'joblib', 'arcticdb.exceptions'
]

for mod in mock_modules:
    sys.modules[mod] = MagicMock()

# Specific mock setup for MetaTrader5
sys.modules['MetaTrader5'].TIMEFRAME_M15 = 15
sys.modules['MetaTrader5'].TIMEFRAME_M1 = 1
sys.modules['MetaTrader5'].TIMEFRAME_D1 = 1440

# Mock numpy and pandas basics
sys.modules['numpy'].nan = float('nan')
sys.modules['numpy'].floating = float
sys.modules['numpy'].number = float
sys.modules['pandas'].DataFrame = MagicMock
sys.modules['pandas'].to_datetime = MagicMock
sys.modules['pandas'].Timestamp = MagicMock
sys.modules['pandas'].Series = MagicMock

# Mock pre_execution_gate
mock_peg = MagicMock()
sys.modules['pre_execution_gate'] = mock_peg

import sentinel_slow_loop

class TestPushToOrchestrator(unittest.TestCase):
    def setUp(self):
        self.payload = {
            "symbol": "EURUSD",
            "direction": "BUY",
            "wasserstein_state": "NORMAL",
            "tag": "test_tag",
            "sl": 1.0800,
            "tp": 1.1000,
            "conviction": 0.85,
            "size_multiplier": 1.0
        }

    @patch('sentinel_slow_loop.os.getenv')
    @patch('sentinel_slow_loop.logging.error')
    @patch('sentinel_slow_loop.open', new_callable=mock_open)
    def test_push_to_orchestrator_no_endpoint(self, mock_file, mock_log_error, mock_getenv):
        mock_getenv.return_value = None

        sentinel_slow_loop.push_to_orchestrator(self.payload)

        mock_log_error.assert_any_call("[COGNITION_ROUTE] EXECUTION_ENDPOINT_URL not found in .env. Falling back to local queue.")
        mock_file.assert_called()

    @patch('sentinel_slow_loop.os.getenv')
    @patch('sentinel_slow_loop.mt5')
    @patch('sentinel_slow_loop.run_all_gates')
    @patch('sentinel_slow_loop.Path.exists')
    @patch('sentinel_slow_loop.open', new_callable=mock_open)
    @patch('sentinel_slow_loop.logging.error')
    def test_push_to_orchestrator_with_endpoint_gate_blocked(self, mock_log_error, mock_file, mock_path_exists, mock_run_gates, mock_mt5, mock_getenv):
        mock_getenv.return_value = "http://localhost:8000"

        # Mock MT5 account info
        mock_mt5.account_info.return_value = MagicMock(equity=10000.0)
        mock_mt5.symbol_info.return_value = MagicMock(ask=1.0900, bid=1.0890)

        # Mock gates blocked
        mock_verdict = MagicMock()
        mock_verdict.approved = False
        mock_verdict.summary.return_value = "Blocked by test"
        mock_run_gates.return_value = mock_verdict

        sentinel_slow_loop.push_to_orchestrator(self.payload)

        mock_run_gates.assert_called()
        mock_log_error.assert_any_call("[GATE_LAYER] SIGNAL BLOCKED: Blocked by test")
        mock_file.assert_called()

    @patch('sentinel_slow_loop.os.getenv')
    @patch('sentinel_slow_loop.mt5')
    @patch('sentinel_slow_loop.run_all_gates')
    @patch('sentinel_slow_loop.Path.exists')
    @patch('sentinel_slow_loop.open', new_callable=mock_open)
    def test_push_to_orchestrator_with_endpoint_gate_approved(self, mock_file, mock_path_exists, mock_run_gates, mock_mt5, mock_getenv):
        mock_getenv.return_value = "http://localhost:8000"

        # Mock MT5 account info
        mock_mt5.account_info.return_value = MagicMock(equity=10000.0)
        mock_mt5.symbol_info.return_value = MagicMock(ask=1.0900, bid=1.0890)

        # Mock gates approved
        mock_verdict = MagicMock()
        mock_verdict.approved = True
        mock_run_gates.return_value = mock_verdict

        # Mock pending approvals file exists and is empty
        mock_path_exists.return_value = True
        mock_file.return_value.read.return_value = "[]"

        sentinel_slow_loop.push_to_orchestrator(self.payload)

        mock_run_gates.assert_called()
        # Should call open for reading pending_approvals and then for writing
        self.assertGreaterEqual(mock_file.call_count, 2)

if __name__ == '__main__':
    unittest.main()
