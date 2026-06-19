import unittest
from unittest.mock import MagicMock, patch
import sys

# Mock MetaTrader5 before importing the module under test
mock_mt5 = MagicMock()
sys.modules["MetaTrader5"] = mock_mt5

# Mock numpy because it's required by tp_placement_engine but missing in environment
mock_np = MagicMock()
sys.modules["numpy"] = mock_np

# Mock other internal modules
mock_tp_engine = MagicMock()
sys.modules["tp_placement_engine"] = mock_tp_engine
mock_profit_manager = MagicMock()
sys.modules["profit_manager_v28_34"] = mock_profit_manager
mock_fastapi_sniper = MagicMock()
sys.modules["fastapi_sniper"] = mock_fastapi_sniper

from zeta_live_reanchor import reanchor_all

class TestZetaLiveReanchor(unittest.TestCase):
    def setUp(self):
        mock_mt5.reset_mock()
        mock_tp_engine.reset_mock()
        mock_profit_manager.reset_mock()
        mock_fastapi_sniper.reset_mock()

        # Default MT5 behavior
        mock_mt5.initialize.return_value = True
        mock_mt5.ORDER_TYPE_BUY = 0
        mock_mt5.ORDER_TYPE_SELL = 1
        mock_mt5.TRADE_ACTION_SLTP = 6
        mock_mt5.TRADE_RETCODE_DONE = 10009

    def test_reanchor_all_mt5_init_fail(self):
        mock_mt5.initialize.return_value = False
        mock_mt5.last_error.return_value = (-1, "Init failed")

        reanchor_all()

        mock_mt5.initialize.assert_called_once()
        mock_mt5.positions_get.assert_not_called()
        mock_mt5.shutdown.assert_not_called()

    def test_reanchor_all_no_positions(self):
        mock_mt5.positions_get.return_value = None

        reanchor_all()

        mock_mt5.positions_get.assert_called_once()
        mock_mt5.shutdown.assert_called_once()

    def test_reanchor_all_compliant_position(self):
        pos = MagicMock()
        pos.ticket = 123
        pos.symbol = "EURUSD"
        pos.type = mock_mt5.ORDER_TYPE_BUY
        pos.price_open = 1.1000
        pos.sl = 1.0900
        pos.tp = 1.1200

        mock_mt5.positions_get.return_value = [pos]

        mock_engine = MagicMock()
        mock_tp_engine.TPPlacementEngine.return_value = mock_engine

        audit = MagicMock()
        audit.is_valid = True
        mock_engine.audit_open_position.return_value = audit

        reanchor_all()

        mock_engine.audit_open_position.assert_called_once()
        mock_mt5.order_send.assert_not_called()
        mock_mt5.shutdown.assert_called_once()

    def test_reanchor_all_crypto_veto(self):
        pos = MagicMock()
        pos.ticket = 456
        pos.symbol = "BTCUSD"
        pos.type = mock_mt5.ORDER_TYPE_BUY

        mock_mt5.positions_get.return_value = [pos]

        mock_engine = MagicMock()
        mock_tp_engine.TPPlacementEngine.return_value = mock_engine

        audit = MagicMock()
        audit.is_valid = False
        audit.rejection_reason = "CRYPTO VETO"
        audit.asset_class.name = "CRYPTO"
        mock_engine.audit_open_position.return_value = audit

        reanchor_all()

        mock_fastapi_sniper.execute_exit.assert_called_once_with(pos.ticket, pos.symbol, "ZETA_CRYPTO_VETO")
        mock_mt5.shutdown.assert_called_once()

    def test_reanchor_all_fix_position_structural(self):
        pos = MagicMock()
        pos.ticket = 789
        pos.symbol = "GBPUSD"
        pos.type = mock_mt5.ORDER_TYPE_BUY
        pos.price_open = 1.2000
        pos.sl = 1.1900
        pos.tp = 1.2500

        mock_mt5.positions_get.return_value = [pos]

        mock_engine = MagicMock()
        mock_tp_engine.TPPlacementEngine.return_value = mock_engine

        audit = MagicMock()
        audit.is_valid = False
        audit.rejection_reason = "Too far"
        audit.asset_class.name = "FOREX_MAJOR"
        mock_engine.audit_open_position.return_value = audit

        val = MagicMock()
        val.structural_level.price = 1.2300
        mock_engine.validate_tp_placement.return_value = val

        mock_mt5.order_send.return_value.retcode = mock_mt5.TRADE_RETCODE_DONE

        reanchor_all()

        mock_mt5.order_send.assert_called_once()
        sent_request = mock_mt5.order_send.call_args[0][0]
        assert sent_request["tp"] == 1.2300
        assert sent_request["position"] == pos.ticket
        mock_mt5.shutdown.assert_called_once()

    def test_reanchor_all_fix_position_ceiling(self):
        pos = MagicMock()
        pos.ticket = 101
        pos.symbol = "GBPUSD"
        pos.type = mock_mt5.ORDER_TYPE_SELL
        pos.price_open = 1.2000
        pos.sl = 1.2100
        pos.tp = 1.1500

        mock_mt5.positions_get.return_value = [pos]

        mock_engine = MagicMock()
        mock_tp_engine.TPPlacementEngine.return_value = mock_engine

        audit = MagicMock()
        audit.is_valid = False
        audit.rejection_reason = "Too far"
        audit.asset_class.name = "FOREX_MAJOR"
        mock_engine.audit_open_position.return_value = audit

        val = MagicMock()
        val.structural_level = None
        val.binding_ceiling_price = 1.1700
        mock_engine.validate_tp_placement.return_value = val

        mock_mt5.order_send.return_value.retcode = mock_mt5.TRADE_RETCODE_DONE

        reanchor_all()

        mock_mt5.order_send.assert_called_once()
        sent_request = mock_mt5.order_send.call_args[0][0]
        assert sent_request["tp"] == 1.1700
        mock_mt5.shutdown.assert_called_once()

    def test_reanchor_all_fix_position_no_fallback(self):
        pos = MagicMock()
        pos.ticket = 102
        pos.symbol = "GBPUSD"

        mock_mt5.positions_get.return_value = [pos]

        mock_engine = MagicMock()
        mock_tp_engine.TPPlacementEngine.return_value = mock_engine

        audit = MagicMock()
        audit.is_valid = False
        audit.rejection_reason = "Too far"
        audit.asset_class.name = "FOREX_MAJOR"
        mock_engine.audit_open_position.return_value = audit

        val = MagicMock()
        val.structural_level = None
        val.binding_ceiling_price = None
        mock_engine.validate_tp_placement.return_value = val

        reanchor_all()

        mock_mt5.order_send.assert_not_called()
        mock_mt5.shutdown.assert_called_once()

if __name__ == "__main__":
    unittest.main()
