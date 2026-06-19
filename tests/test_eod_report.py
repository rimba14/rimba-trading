import pytest
from unittest.mock import patch, MagicMock
import eod_report
from datetime import datetime, time
import json

@pytest.fixture
def mock_mt5():
    with patch('eod_report.mt5') as mocked_mt5:
        mocked_mt5.initialize.return_value = True
        mocked_mt5.DEAL_TYPE_BUY = 0
        mocked_mt5.DEAL_TYPE_SELL = 1
        mocked_mt5.DEAL_ENTRY_OUT = 1
        yield mocked_mt5

@pytest.fixture
def mock_requests():
    with patch('eod_report.requests') as mocked_requests:
        mock_response = MagicMock()
        mock_response.status_code = 200
        mocked_requests.post.return_value = mock_response
        yield mocked_requests

def test_generate_eod_report_mt5_init_fail(mock_mt5, mock_requests, capsys):
    mock_mt5.initialize.return_value = False

    eod_report.generate_eod_report()

    captured = capsys.readouterr()
    assert "MT5 Initialization failed." in captured.out
    mock_mt5.initialize.assert_called_once()
    mock_requests.post.assert_not_called()

@patch('eod_report.datetime')
def test_generate_eod_report_history_none(mock_datetime, mock_mt5, mock_requests, capsys):
    # Setup fixed time
    fixed_now = datetime(2023, 10, 27, 18, 0, 0)
    mock_datetime.now.return_value = fixed_now
    mock_datetime.combine.side_effect = datetime.combine

    mock_mt5.history_deals_get.return_value = None
    mock_mt5.last_error.return_value = (-1, "Mock Error")

    eod_report.generate_eod_report()

    captured = capsys.readouterr()
    assert "No history found. Error code: (-1, 'Mock Error')" in captured.out
    mock_mt5.shutdown.assert_called_once()
    mock_requests.post.assert_not_called()

@patch('eod_report.datetime')
def test_generate_eod_report_success_profitable(mock_datetime, mock_mt5, mock_requests, capsys):
    fixed_now = datetime(2023, 10, 27, 18, 0, 0)
    mock_datetime.now.return_value = fixed_now
    mock_datetime.combine.side_effect = datetime.combine

    # Mock deals: 2 profitable trades
    # d.type in [mt5.DEAL_TYPE_BUY, mt5.DEAL_TYPE_SELL] and d.entry == mt5.DEAL_ENTRY_OUT
    deal1 = MagicMock(type=0, entry=1, profit=100.0, commission=-2.0, swap=-1.0)
    deal2 = MagicMock(type=1, entry=1, profit=50.0, commission=-1.0, swap=-0.5)
    mock_mt5.history_deals_get.return_value = [deal1, deal2]

    mock_acc = MagicMock()
    mock_acc.equity = 10500.0
    mock_mt5.account_info.return_value = mock_acc

    eod_report.generate_eod_report()

    captured = capsys.readouterr()
    assert "EOD Report dispatched successfully to Discord." in captured.out

    mock_requests.post.assert_called_once()
    _, kwargs = mock_requests.post.call_args
    payload = json.loads(kwargs['data'])
    msg = payload['content']
    assert "🚀 ADAPTIVE SENTINEL EOD REPORT" in msg
    assert "Total Trades: 2" in msg
    assert "Net PnL: $145.50" in msg
    assert "Win Rate: 100.0%" in msg
    assert "Total Equity: $10,500.00" in msg
    mock_mt5.shutdown.assert_called_once()

@patch('eod_report.datetime')
def test_generate_eod_report_success_losing(mock_datetime, mock_mt5, mock_requests, capsys):
    fixed_now = datetime(2023, 10, 27, 18, 0, 0)
    mock_datetime.now.return_value = fixed_now
    mock_datetime.combine.side_effect = datetime.combine

    # Mock deals: 1 losing trade
    deal1 = MagicMock(type=0, entry=1, profit=-100.0, commission=-2.0, swap=-1.0)
    mock_mt5.history_deals_get.return_value = [deal1]

    mock_acc = MagicMock()
    mock_acc.equity = 9897.0
    mock_mt5.account_info.return_value = mock_acc

    eod_report.generate_eod_report()

    _, kwargs = mock_requests.post.call_args
    payload = json.loads(kwargs['data'])
    msg = payload['content']
    assert "📉 ADAPTIVE SENTINEL EOD REPORT" in msg
    assert "Net PnL: $-103.00" in msg
    assert "Win Rate: 0.0%" in msg
    mock_mt5.shutdown.assert_called_once()

@patch('eod_report.datetime')
def test_generate_eod_report_no_trades(mock_datetime, mock_mt5, mock_requests, capsys):
    fixed_now = datetime(2023, 10, 27, 18, 0, 0)
    mock_datetime.now.return_value = fixed_now
    mock_datetime.combine.side_effect = datetime.combine

    mock_mt5.history_deals_get.return_value = []

    mock_acc = MagicMock()
    mock_acc.equity = 10000.0
    mock_mt5.account_info.return_value = mock_acc

    eod_report.generate_eod_report()

    _, kwargs = mock_requests.post.call_args
    payload = json.loads(kwargs['data'])
    msg = payload['content']
    assert "⚖️ ADAPTIVE SENTINEL EOD REPORT" in msg
    assert "Total Trades: 0" in msg
    assert "Win Rate: 0.0%" in msg
    mock_mt5.shutdown.assert_called_once()

@patch('eod_report.datetime')
def test_generate_eod_report_acc_none(mock_datetime, mock_mt5, mock_requests, capsys):
    fixed_now = datetime(2023, 10, 27, 18, 0, 0)
    mock_datetime.now.return_value = fixed_now
    mock_datetime.combine.side_effect = datetime.combine

    mock_mt5.history_deals_get.return_value = []
    mock_mt5.account_info.return_value = None

    eod_report.generate_eod_report()

    _, kwargs = mock_requests.post.call_args
    payload = json.loads(kwargs['data'])
    msg = payload['content']
    assert "Total Equity: $0.00" in msg
    mock_mt5.shutdown.assert_called_once()

def test_generate_eod_report_webhook_fail(mock_mt5, mock_requests, capsys):
    mock_requests.post.return_value.status_code = 400
    mock_requests.post.return_value.text = "Bad Request"

    mock_mt5.history_deals_get.return_value = []
    mock_mt5.account_info.return_value = MagicMock(equity=10000.0)

    eod_report.generate_eod_report()

    captured = capsys.readouterr()
    assert "Failed to send report. Status: 400" in captured.out
    mock_mt5.shutdown.assert_called_once()

def test_generate_eod_report_webhook_exception(mock_mt5, mock_requests, capsys):
    mock_requests.post.side_effect = Exception("Connection error")

    mock_mt5.history_deals_get.return_value = []
    mock_mt5.account_info.return_value = MagicMock(equity=10000.0)

    eod_report.generate_eod_report()

    captured = capsys.readouterr()
    assert "Webhook Error: Connection error" in captured.out
    mock_mt5.shutdown.assert_called_once()
