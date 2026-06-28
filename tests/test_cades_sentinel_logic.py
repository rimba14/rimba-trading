import sys
from unittest.mock import MagicMock, patch

# Mock MetaTrader5 before importing cades_sentinel
mock_mt5 = MagicMock()
sys.modules['MetaTrader5'] = mock_mt5

import cades_sentinel

def test_get_all_positions():
    mock_mt5.positions_get.side_effect = [
        (MagicMock(ticket=1),), # First call for MAGIC_NUMBER
        (MagicMock(ticket=2),)  # Second call for legacy magic 143
    ]
    with patch('sentinel_config.MAGIC_NUMBER', 12345):
        positions = cades_sentinel._get_all_positions()
        assert len(positions) == 2
        assert positions[0].ticket == 1
        assert positions[1].ticket == 2

def test_calculate_macro_atr_success():
    symbol = "EURUSD"
    price_open = 1.1000
    mock_mt5.TIMEFRAME_M15 = 15
    mock_mt5.copy_rates_from_pos.return_value = [
        {'high': 1.1010, 'low': 1.0990, 'close': 1.1000},
        {'high': 1.1020, 'low': 1.1000, 'close': 1.1010},
    ]
    atr = cades_sentinel._calculate_macro_atr(symbol, price_open)
    # Floor is 0.0020 * 1.1 = 0.0022
    # TR calculation: max(1.1020-1.1000, 1.1020-1.1000, 1.1000-1.1000) = 0.0020
    # ATR is mean(0.0020) = 0.0020.
    # Floor 0.0022 should be binding.
    assert atr == 0.0022

def test_handle_naked_rescue_needed():
    pos = MagicMock(sl=0.0, tp=0.0, ticket=123, symbol="EURUSD", price_open=1.1000, type=0) # mt5.ORDER_TYPE_BUY = 0
    macro_atr = 0.0010
    digits = 5
    mock_mt5.TRADE_ACTION_SLTP = 1
    mock_mt5.ORDER_TYPE_BUY = 0
    mock_mt5.order_send.return_value = MagicMock(retcode=0)

    rescued = cades_sentinel._handle_naked_rescue(pos, macro_atr, digits)
    assert rescued is True
    mock_mt5.order_send.assert_called_once()
    args = mock_mt5.order_send.call_args[0][0]
    assert args['sl'] == round(1.1000 - 3.5 * 0.0010, 5)
    assert args['tp'] == round(1.1000 + 5.25 * 0.0010, 5)

def test_main_orchestration():
    mock_mt5.initialize.return_value = True
    with patch('cades_sentinel._get_all_positions') as mock_get_pos, \
         patch('cades_sentinel.load_perception_state') as mock_load_state, \
         patch('cades_sentinel._process_position') as mock_process:

        mock_get_pos.return_value = [MagicMock(ticket=1), MagicMock(ticket=2)]
        mock_load_state.return_value = {}

        cades_sentinel.main()

        assert mock_process.call_count == 2
        mock_mt5.shutdown.assert_called_once()

if __name__ == "__main__":
    try:
        test_get_all_positions()
        print("test_get_all_positions passed")
        test_calculate_macro_atr_success()
        print("test_calculate_macro_atr_success passed")
        test_handle_naked_rescue_needed()
        print("test_handle_naked_rescue_needed passed")
        test_main_orchestration()
        print("test_main_orchestration passed")
    except Exception as e:
        print(f"Tests failed: {e}")
        sys.exit(1)
