import sys
from unittest import mock
import unittest
import math

# Extensive Mocking to handle environment missing dependencies
mock_mt5 = mock.Mock()
sys.modules["MetaTrader5"] = mock_mt5

mock_fastapi = mock.Mock()
sys.modules["fastapi"] = mock_fastapi
sys.modules["uvicorn"] = mock.Mock()
sys.modules["pydantic"] = mock.Mock()
sys.modules["dotenv"] = mock.Mock()

# Mock agents.risk_agent
mock_risk_agent = mock.Mock()
sys.modules["agents"] = mock.Mock()
sys.modules["agents.risk_agent"] = mock_risk_agent

# Mock other potential missing local imports if necessary
sys.modules["capital_wall"] = mock.Mock()

mock_sentinel_config = mock.Mock()
mock_sentinel_config.WATCHLIST = []
mock_sentinel_config.KELLY_FRACTION = 0.2
mock_sentinel_config.PORTFOLIO_HEAT_CAP = 0.2
mock_sentinel_config.HARD_RISK_CAP = 0.02
mock_sentinel_config.MAGIC_NUMBER = 123
mock_sentinel_config.AC_LARGE_ORDER_THRESHOLD = 10.0
sys.modules["sentinel_config"] = mock_sentinel_config

sys.modules["monitor_sentinel"] = mock.Mock()
sys.modules["arcticdb"] = mock.Mock()
sys.modules["tp_placement_engine"] = mock.Mock()
sys.modules["profit_manager_v28_34"] = mock.Mock()
sys.modules["pre_execution_gate"] = mock.Mock()
sys.modules["psutil"] = mock.Mock()

import fastapi_sniper

class TestFastApiSniper(unittest.TestCase):
    def test_get_structural_multiplier(self):
        self.assertEqual(fastapi_sniper.get_structural_multiplier("EURUSD"), 6.0)
        self.assertEqual(fastapi_sniper.get_structural_multiplier("BTCUSD"), 4.0)
        self.assertEqual(fastapi_sniper.get_structural_multiplier("NAS100"), 4.0)
        self.assertEqual(fastapi_sniper.get_structural_multiplier("XAUUSD"), 4.0)

    def test_calculate_kelly_lot_unified_atr(self):
        symbol = "EURUSD"
        conviction = 0.8

        mock_info = mock.Mock()
        mock_info.digits = 5
        mock_info.point = 0.00001
        mock_info.trade_tick_value = 1.0
        mock_info.trade_tick_size = 0.00001
        mock_info.volume_step = 0.01
        mock_info.volume_min = 0.01
        mock_info.volume_max = 100.0
        mock_mt5.symbol_info.return_value = mock_info

        mock_tick = mock.Mock()
        mock_tick.ask = 1.1000
        mock_tick.bid = 1.0999
        mock_tick.bid_volume = 10.0
        mock_tick.ask_volume = 10.0
        mock_mt5.symbol_info_tick.return_value = mock_tick

        mock_acc = mock.Mock()
        mock_acc.equity = 10000.0
        mock_acc.balance = 10000.0

        with mock.patch("fastapi_sniper.get_cached_account_info", return_value=mock_acc), \
             mock.patch("fastapi_sniper.calculate_structural_atr_d1", return_value=0.0020), \
             mock.patch("fastapi_sniper.get_structural_multiplier", return_value=6.0), \
             mock.patch("agents.risk_agent.calculate_volatility_scalar", return_value=1.0), \
             mock.patch("fastapi_sniper.load_risk_config", return_value={"health_size_multiplier": 1.0}):

            lot = fastapi_sniper.calculate_kelly_lot(symbol, conviction)
            self.assertGreater(lot, 0)
            print(f"Calculated lot: {lot}")

if __name__ == '__main__':
    unittest.main()
