import sys
from unittest.mock import MagicMock, patch

# Mock py_clob_client_v2 and its components before importing polymarket_weather_daemon
sys.modules['py_clob_client_v2'] = MagicMock()
sys.modules['py_clob_client_v2.client'] = MagicMock()
sys.modules['py_clob_client_v2.clob_types'] = MagicMock()

import pytest
import os

from polymarket_weather_daemon import WeatherTradingDaemon

def test_daemon_init_with_arguments():
    # Test initialization with explicit constructor arguments
    yes_tok = "yes_123"
    no_tok = "no_456"
    daemon = WeatherTradingDaemon(yes_token=yes_tok, no_token=no_tok)
    assert daemon.yes_token == yes_tok
    assert daemon.no_token == no_tok

def test_daemon_init_with_env_variables(monkeypatch):
    # Test initialization with environment variables
    monkeypatch.setenv("POLYMARKET_WEATHER_YES_TOKEN", "env_yes_789")
    monkeypatch.setenv("POLYMARKET_WEATHER_NO_TOKEN", "env_no_012")

    daemon = WeatherTradingDaemon()
    assert daemon.yes_token == "env_yes_789"
    assert daemon.no_token == "env_no_012"

@patch('polymarket_weather_daemon.requests.get')
def test_daemon_init_with_discovery(mock_get):
    # Test initialization with dynamic discovery (and empty args/env)
    # Mock Gamma API response
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "markets": [
            {
                "active": True,
                "closed": False,
                "question": "Will it rain in London on Sunday?",
                "clobTokenIds": ["discovered_yes", "discovered_no"]
            }
        ]
    }
    mock_get.return_value = mock_resp

    with patch.dict(os.environ, {}, clear=True):
        daemon = WeatherTradingDaemon()
        assert daemon.yes_token == "discovered_yes"
        assert daemon.no_token == "discovered_no"

def test_daemon_init_fallback_error():
    # Test that initialization raises ValueError when discovery fails and no args/env provided
    # Force discovery to fail by patching requests.get to raise an exception
    with patch('polymarket_weather_daemon.requests.get', side_effect=Exception("API Down")):
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ValueError) as excinfo:
                WeatherTradingDaemon()
            assert "Polymarket weather tokens are not configured" in str(excinfo.value)
