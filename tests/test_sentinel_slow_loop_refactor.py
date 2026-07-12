import os
import sys
import unittest
import pandas as pd
import numpy as np
from collections import defaultdict
from unittest.mock import MagicMock, patch

# Ensure path imports work
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import sentinel_slow_loop

class TestSentinelSlowLoopRefactor(unittest.TestCase):

    def setUp(self):
        # Reset globals for clean state
        sentinel_slow_loop._MODEL_DRIFT_HALT = False
        sentinel_slow_loop._LAST_UPDATE = {}
        sentinel_slow_loop._OFFICIAL_REGIME = {}
        sentinel_slow_loop._WASSERSTEIN_HISTORY = defaultdict(list)
        sentinel_slow_loop._TICK_STARVATION_DETECTED = False
        sentinel_slow_loop._INDEX_STARVATION_DETECTED = False

    def test_preflight_and_macro_checks_halted(self):
        # When model drift halt is True, preflight should return False
        sentinel_slow_loop._MODEL_DRIFT_HALT = True
        success, m_state = sentinel_slow_loop._preflight_and_macro_checks("EURUSD", force_refresh=True)
        self.assertFalse(success)
        self.assertIsNone(m_state)

    def test_preflight_and_macro_checks_cooldown(self):
        # When within cooldown period, should return False
        sentinel_slow_loop._LAST_UPDATE["EURUSD"] = sentinel_slow_loop.time.time()
        success, m_state = sentinel_slow_loop._preflight_and_macro_checks("EURUSD", force_refresh=False)
        self.assertFalse(success)
        self.assertIsNone(m_state)

    def test_preflight_and_macro_checks_happy_path(self):
        # Happy path preflight
        success, m_state = sentinel_slow_loop._preflight_and_macro_checks("EURUSD", force_refresh=True)
        self.assertTrue(success)
        self.assertIsNotNone(m_state)
        self.assertEqual(m_state["global_macro_sentiment"], 0.0)

    @patch('sentinel_slow_loop.mt5')
    @patch('sentinel_slow_loop.sigproc')
    def test_ingest_market_data_happy_path(self, mock_sigproc, mock_mt5):
        # Mock MT5 symbol_info_tick and sigproc tick dataframe returning a valid DF
        df_mock = pd.DataFrame({'close': range(600), 'tick_volume': [1]*600})
        mock_sigproc.get_tick_dataframe.return_value = df_mock

        df_res, quality, starved = sentinel_slow_loop._ingest_market_data("EURUSD")
        self.assertEqual(len(df_res), 600)
        self.assertEqual(quality, "PRISTINE")
        self.assertFalse(starved)

    @patch('sentinel_slow_loop.mt5')
    @patch('sentinel_slow_loop.sigproc')
    def test_ingest_market_data_starved(self, mock_sigproc, mock_mt5):
        # Mock insufficient ticks
        mock_sigproc.get_tick_dataframe.return_value = None

        # Mock MT5 copy_rates_from_pos returning valid fallback data
        mock_rates = np.array(
            [(sentinel_slow_loop.time.time(), 1.1000, 1.1010, 1.0990, 1.1005, 100, 0, 10)],
            dtype=[('time', '<i8'), ('open', '<f8'), ('high', '<f8'), ('low', '<f8'), ('close', '<f8'), ('tick_volume', '<i8'), ('spread', '<i8'), ('real_volume', '<i8')]
        )
        mock_rates = np.repeat(mock_rates, 600)  # copy to get length >= 512
        mock_mt5.copy_rates_from_pos.return_value = mock_rates

        # Use a CORE_MAJOR symbol to trigger _TICK_STARVATION_DETECTED
        df_res, quality, starved = sentinel_slow_loop._ingest_market_data("EURUSD")
        self.assertIsNotNone(df_res)
        self.assertEqual(quality, "DEGRADED")
        self.assertTrue(starved)
        self.assertTrue(sentinel_slow_loop._TICK_STARVATION_DETECTED)

        # Use an index symbol to trigger _INDEX_STARVATION_DETECTED
        sentinel_slow_loop._INDEX_STARVATION_DETECTED = False
        df_res2, quality2, starved2 = sentinel_slow_loop._ingest_market_data("NAS100")
        self.assertTrue(sentinel_slow_loop._INDEX_STARVATION_DETECTED)

    def test_check_zero_variance_bypass_active(self):
        # Not stagnant, so should return False
        df_m15 = pd.DataFrame({'close': np.sin(np.linspace(0, 10, 100)), 'tick_volume': [1]*100})
        bypass, result = sentinel_slow_loop._check_zero_variance_bypass("EURUSD", df_m15, None, False, {})
        self.assertFalse(bypass)
        self.assertIsNone(result)

    def test_check_zero_variance_bypass_stagnant(self):
        # Stagnant price variance, should return True with stagnant state dict
        df_m15 = pd.DataFrame({'close': [1.1000]*100, 'tick_volume': [0]*100})
        bypass, result = sentinel_slow_loop._check_zero_variance_bypass("EURUSD", df_m15, None, False, {})
        self.assertTrue(bypass)
        self.assertEqual(result["wasserstein_state"], "MARKET_CLOSED_OR_STAGNANT")
        self.assertEqual(result["data_quality_flag"], "DEAD_MARKET")

    def test_calculate_ta_features(self):
        # Test basic TA computation
        df_m15 = pd.DataFrame({'close': np.linspace(1.1000, 1.1100, 100), 'tick_volume': [1]*100})
        df_ta = sentinel_slow_loop._calculate_ta_features(df_m15)
        self.assertIn("W_rsi", df_ta.columns)
        self.assertIn("W_macd", df_ta.columns)
        self.assertIn("Wy_trend", df_ta.columns)
        self.assertIn("B_bbpos", df_ta.columns)
        self.assertIn("WHL_vol", df_ta.columns)
        self.assertIn("S_struct", df_ta.columns)

    @patch('sentinel_slow_loop.STL')
    @patch('sentinel_slow_loop.optimize_fracdiff_d')
    @patch('sentinel_slow_loop.sigproc')
    def test_apply_stl_fracdiff_normalization(self, mock_sigproc, mock_optimize, mock_stl):
        df_ta = pd.DataFrame({
            'open': [1.0]*100, 'high': [1.0]*100, 'low': [1.0]*100, 'close': [1.0]*100,
            'W_rsi': [50]*100, 'WHL_vol': [0.01]*100
        })
        mock_optimize.return_value = (0.45, np.zeros(100))
        mock_sigproc.strict_normalize.return_value = np.zeros(100)

        df_ml, clipped_count, quality = sentinel_slow_loop._apply_stl_fracdiff_normalization("EURUSD", df_ta, "PRISTINE")
        self.assertEqual(quality, "PRISTINE")
        self.assertEqual(clipped_count, 0)
        self.assertEqual(len(df_ml), 100)

    @patch('sentinel_slow_loop.feat_eng')
    def test_run_feature_engineering_happy_path(self, mock_feat_eng):
        df_ml = pd.DataFrame({'close': np.sin(np.linspace(0, 10, 200)), 'tick_volume': [1]*200})
        # Mock engineered features return
        mock_feat_eng.engineer_features.return_value = df_ml.copy()

        df_ml_eng, vrs = sentinel_slow_loop._run_feature_engineering("EURUSD", df_ml, None, None)
        self.assertIsNotNone(df_ml_eng)
        self.assertEqual(vrs, 1.0)
        self.assertIn("fft_amp_1", df_ml_eng.columns)

    def test_validate_ml_data(self):
        # Valid data
        df_ml = pd.DataFrame({
            'frac_diff_price': [1.0]*600,
            'fft_amp_1': [0.1]*600,
            'fft_amp_2': [0.1]*600,
            'fft_amp_3': [0.1]*600
        })
        self.assertTrue(sentinel_slow_loop._validate_ml_data("EURUSD", df_ml, None))

        # Contains NaN in the final row
        df_ml_nan = df_ml.copy()
        df_ml_nan.loc[df_ml_nan.index[-1], 'fft_amp_1'] = np.nan
        self.assertFalse(sentinel_slow_loop._validate_ml_data("EURUSD", df_ml_nan, None))

    @patch('sentinel_slow_loop._wasserstein_clusterer')
    @patch('sentinel_slow_loop._arctic_write')
    def test_calculate_wasserstein_regime(self, mock_arctic_write, mock_clusterer):
        mock_clusterer.get_current_state.return_value = ("LOW-VOL TREND", 0.95, {"LOW-VOL TREND": 0.95})
        df_ml = pd.DataFrame({'frac_diff_price': np.sin(np.linspace(0, 10, 100))})

        state, prob, probs, adj_conv, atr = sentinel_slow_loop._calculate_wasserstein_regime("EURUSD", df_ml, None)
        self.assertEqual(state, "LOW-VOL TREND")
        self.assertEqual(prob, 0.95)
        self.assertEqual(atr, 0.0010)

if __name__ == '__main__':
    unittest.main()
