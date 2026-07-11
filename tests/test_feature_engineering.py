import unittest
from unittest.mock import MagicMock, patch
import sys
import os
import numpy as np
import pandas as pd

# Mock MetaTrader5 before importing feature_engineering
mock_mt5 = MagicMock()
mock_mt5.TIMEFRAME_H1 = 1
mock_mt5.TIMEFRAME_H4 = 2
sys.modules["MetaTrader5"] = mock_mt5

import feature_engineering

class TestFeatureEngineering(unittest.TestCase):

    def test_generate_features_nlp_embeddings_zero_filled(self):
        # Generate dummy ticks for testing
        np.random.seed(42)
        ticks = 100
        df = pd.DataFrame({
            'price': np.cumsum(np.random.normal(0, 1, ticks)) + 100,
            'bid': np.zeros(ticks),
            'ask': np.zeros(ticks),
            'bid_sz': np.random.randint(1, 100, ticks),
            'ask_sz': np.random.randint(1, 100, ticks)
        })
        df['bid'] = df['price'] - 0.01
        df['ask'] = df['price'] + 0.01

        # Use a mock compress method to inspect the full_vector passed to it
        original_compress = feature_engineering.compressor.compress
        mock_compress = MagicMock()
        mock_compress.return_value = np.zeros((ticks, 128))

        with patch.object(feature_engineering.compressor, 'compress', mock_compress):
            features = feature_engineering.generate_features(df)

            # Verify compressor was called once
            mock_compress.assert_called_once()

            # Extract the vector passed to compressor.compress
            called_args, called_kwargs = mock_compress.call_args
            full_vector = called_args[0]

            # The full vector shape should be (ticks, 776) since:
            # 8 base features + 768 NLP embeddings = 776
            self.assertEqual(full_vector.shape, (ticks, 776))

            # Extract the last 768 elements (representing NLP embeddings)
            nlp_part = full_vector[:, -768:]

            # Assert all elements of NLP embeddings are strictly zero
            np.testing.assert_array_equal(nlp_part, np.zeros((ticks, 768), dtype='float32'))

            # Assert that base features are present (first 8 columns) and not all zeros
            base_part = full_vector[:, :8]
            self.assertFalse(np.all(base_part == 0))

    def test_engineer_features(self):
        # Generate dummy data
        df = pd.DataFrame({
            'close': [100 + i for i in range(50)],
            'tick_volume': [1000 for _ in range(50)]
        })

        # Test feature engineering bridge function
        engineered_df = feature_engineering.engineer_features(df)

        self.assertIsNotNone(engineered_df)
        self.assertIn('volume_overdrive', engineered_df.columns)
        self.assertIn('z_vimb', engineered_df.columns)
        self.assertIn('order_flow_entropy', engineered_df.columns)
        self.assertIn('REGIME_MULTI_AGENT_COLLUSION', engineered_df.columns)

if __name__ == "__main__":
    unittest.main()
