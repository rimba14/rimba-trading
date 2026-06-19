import unittest
from unittest.mock import MagicMock, patch
import sys
import json

# Mock MetaTrader5 before importing mt5_socket_bridge
mock_mt5 = MagicMock()
sys.modules['MetaTrader5'] = mock_mt5

import mt5_socket_bridge

class TestMT5SocketBridge(unittest.TestCase):
    def setUp(self):
        self.conn = MagicMock()
        self.addr = ('127.0.0.1', 12345)
        # Reset mock_mt5 for each test
        mock_mt5.reset_mock()

    def test_handle_client_buy_success(self):
        # Setup mock MT5 constants and return values
        mock_mt5.TRADE_ACTION_DEAL = 1
        mock_mt5.ORDER_TYPE_BUY = 0
        mock_mt5.ORDER_TIME_GTC = 0
        mock_mt5.ORDER_FILLING_IOC = 1
        mock_mt5.TRADE_RETCODE_DONE = 10009

        mock_res = MagicMock()
        mock_res.retcode = 10009
        mock_mt5.order_send.return_value = mock_res

        # Setup mock connection
        payload = {
            "command": "buy",
            "symbol": "EURUSD",
            "size": 0.1,
            "sl": 1.0800,
            "tp": 1.1000
        }
        self.conn.recv.return_value = json.dumps(payload).encode('utf-8')

        # Run handle_client
        mt5_socket_bridge.handle_client(self.conn, self.addr)

        # Verify order_send was called
        mock_mt5.order_send.assert_called_once()
        args = mock_mt5.order_send.call_args[0][0]
        self.assertEqual(args['action'], mock_mt5.TRADE_ACTION_DEAL)
        self.assertEqual(args['symbol'], "EURUSD")
        self.assertEqual(args['volume'], 0.1)
        self.assertEqual(args['type'], mock_mt5.ORDER_TYPE_BUY)

        # Verify response sent back
        self.conn.sendall.assert_called()
        response_data = json.loads(self.conn.sendall.call_args[0][0].decode('utf-8'))
        self.assertEqual(response_data['status'], 'success')
        self.assertIn('EXECUTED', response_data['message'])

    def test_handle_client_sell_failure(self):
        # Setup mock MT5
        mock_mt5.TRADE_ACTION_DEAL = 1
        mock_mt5.ORDER_TYPE_SELL = 1
        mock_mt5.TRADE_RETCODE_DONE = 10009

        mock_res = MagicMock()
        mock_res.retcode = 10001 # Failed
        mock_res.comment = "Insufficient funds"
        mock_mt5.order_send.return_value = mock_res

        # Setup mock connection
        payload = {
            "command": "sell",
            "symbol": "GBPUSD",
            "size": 0.2
        }
        self.conn.recv.return_value = json.dumps(payload).encode('utf-8')

        # Run handle_client
        mt5_socket_bridge.handle_client(self.conn, self.addr)

        # Verify response sent back
        self.conn.sendall.assert_called()
        response_data = json.loads(self.conn.sendall.call_args[0][0].decode('utf-8'))
        self.assertEqual(response_data['status'], 'error')
        self.assertIn('Execution failed', response_data['message'])
        self.assertIn('Insufficient funds', response_data['message'])

    def test_handle_client_modify_success(self):
        # Setup mock MT5
        mock_mt5.TRADE_ACTION_SLTP = 6
        mock_mt5.TRADE_RETCODE_DONE = 10009

        mock_res = MagicMock()
        mock_res.retcode = 10009
        mock_mt5.order_send.return_value = mock_res

        # Setup mock connection
        payload = {
            "command": "modify",
            "symbol": "EURUSD",
            "ticket": 123456,
            "sl": 1.0850,
            "tp": 1.0950
        }
        self.conn.recv.return_value = json.dumps(payload).encode('utf-8')

        # Run handle_client
        mt5_socket_bridge.handle_client(self.conn, self.addr)

        # Verify order_send was called
        mock_mt5.order_send.assert_called_once()
        args = mock_mt5.order_send.call_args[0][0]
        self.assertEqual(args['action'], mock_mt5.TRADE_ACTION_SLTP)
        self.assertEqual(args['position'], 123456)

        # Verify response
        response_data = json.loads(self.conn.sendall.call_args[0][0].decode('utf-8'))
        self.assertEqual(response_data['status'], 'success')
        self.assertIn('Modified', response_data['message'])

    def test_handle_client_cancel(self):
        # Cancel just returns success in current implementation
        payload = {
            "command": "cancel",
            "symbol": "EURUSD",
            "ticket": 123456
        }
        self.conn.recv.return_value = json.dumps(payload).encode('utf-8')

        mt5_socket_bridge.handle_client(self.conn, self.addr)

        response_data = json.loads(self.conn.sendall.call_args[0][0].decode('utf-8'))
        self.assertEqual(response_data['status'], 'success')
        self.assertIn('Cancelled', response_data['message'])

    def test_handle_client_unknown_command(self):
        payload = {"command": "unknown"}
        self.conn.recv.return_value = json.dumps(payload).encode('utf-8')

        mt5_socket_bridge.handle_client(self.conn, self.addr)

        response_data = json.loads(self.conn.sendall.call_args[0][0].decode('utf-8'))
        self.assertEqual(response_data['status'], 'error')
        self.assertEqual(response_data['message'], 'UNKNOWN COMMAND')

if __name__ == '__main__':
    unittest.main()
