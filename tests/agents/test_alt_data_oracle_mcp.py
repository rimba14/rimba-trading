import pytest
import json
import sys
from unittest.mock import MagicMock, patch

# Define a mock for the mcp.tool decorator that returns the original function
def mock_tool_decorator(*args, **kwargs):
    def decorator(f):
        return f
    return decorator

# Setup mocks for dependencies
mock_mcp_instance = MagicMock()
mock_mcp_instance.tool.side_effect = mock_tool_decorator

mock_mcp_module = MagicMock()
mock_mcp_module.server.fastmcp.FastMCP.return_value = mock_mcp_instance

# Mock dependencies before importing the module
sys.modules['mcp'] = mock_mcp_module
sys.modules['mcp.server'] = mock_mcp_module.server
sys.modules['mcp.server.fastmcp'] = mock_mcp_module.server.fastmcp
sys.modules['yfinance'] = MagicMock()

# Now import the oracle
import agents.alt_data_oracle_mcp as oracle

def test_fetch_unstructured_sentiment_success():
    """Test happy path with valid news headlines."""
    mock_news = [
        {
            "title": "Stock Market Rises",
            "publisher": "Financial Times",
            "link": "http://ft.com/1",
            "providerPublishTime": 1700000000,
            "type": "STORY"
        },
        {
            "title": "Tech Earnings Strong",
            "publisher": "Reuters",
            "link": "http://reuters.com/1",
            "providerPublishTime": 1700000060,
            "type": "STORY"
        }
    ]

    with patch('yfinance.Ticker') as mock_ticker:
        mock_instance = mock_ticker.return_value
        mock_instance.news = mock_news

        result_json = oracle.fetch_unstructured_sentiment("AAPL", "Equity")
        result = json.loads(result_json)

        assert result["symbol"] == "AAPL"
        assert result["asset_class"] == "Equity"
        assert result["count"] == 2
        assert len(result["headlines"]) == 2
        assert result["headlines"][0]["title"] == "Stock Market Rises"
        assert result["headlines"][1]["publisher"] == "Reuters"

def test_fetch_unstructured_sentiment_no_news():
    """Test fallback when no news is found."""
    with patch('yfinance.Ticker') as mock_ticker:
        mock_instance = mock_ticker.return_value
        mock_instance.news = []

        result_json = oracle.fetch_unstructured_sentiment("EURUSD", "Forex")
        result = json.loads(result_json)

        assert result["status"] == "NO_DATA"
        assert result["symbol"] == "EURUSD"
        assert "No recent headlines" in result["message"]
        assert result["headlines"] == []

def test_fetch_unstructured_sentiment_exception():
    """Test error handling when an exception occurs."""
    with patch('yfinance.Ticker') as mock_ticker:
        mock_ticker.side_effect = Exception("API Timeout")

        result_json = oracle.fetch_unstructured_sentiment("BTCUSD", "Crypto")
        result = json.loads(result_json)

        assert result["status"] == "ERROR"
        assert "Sentiment Fetch Failed: API Timeout" in result["message"]

def test_fetch_unstructured_sentiment_capping():
    """Test that headlines are capped at 25."""
    mock_news = [
        {
            "title": f"Headline {i}",
            "publisher": "News Corp",
            "link": f"http://news.com/{i}",
            "providerPublishTime": 1700000000 + i,
            "type": "STORY"
        }
        for i in range(30)
    ]

    with patch('yfinance.Ticker') as mock_ticker:
        mock_instance = mock_ticker.return_value
        mock_instance.news = mock_news

        result_json = oracle.fetch_unstructured_sentiment("TSLA", "Equity")
        result = json.loads(result_json)

        assert result["count"] == 25
        assert len(result["headlines"]) == 25
        assert result["headlines"][0]["title"] == "Headline 0"
        assert result["headlines"][24]["title"] == "Headline 24"
