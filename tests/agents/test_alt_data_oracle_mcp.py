import sys
import os
import json
from unittest.mock import MagicMock, patch

# Mock FastMCP before importing the module under test
class MockFastMCP:
    def __init__(self, *args, **kwargs):
        pass
    def tool(self):
        def decorator(func):
            return func
        return decorator
    def run(self):
        pass

mock_mcp_module = MagicMock()
mock_mcp_module.FastMCP = MockFastMCP
sys.modules['mcp.server.fastmcp'] = mock_mcp_module

# Mock yfinance as well, since it is not installed/needed in raw test env
mock_yf = MagicMock()
sys.modules['yfinance'] = mock_yf

# Add root directory to path to allow importing from agents/
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))

from agents.alt_data_oracle_mcp import fetch_unstructured_sentiment

def test_fetch_unstructured_sentiment_success():
    """
    Test fetch_unstructured_sentiment when news headlines are found (happy path).
    """
    mock_news = [
        {
            "title": "Black Swan Event Looming",
            "publisher": "Financial Times",
            "link": "https://ft.com/123",
            "providerPublishTime": 1700000000,
            "type": "STORY"
        },
        {
            "title": "Fed rate cut expected",
            "publisher": "Reuters",
            "link": "https://reuters.com/456",
            "providerPublishTime": 1700000100,
            "type": "STORY"
        }
    ]

    with patch.object(mock_yf, "Ticker") as mock_ticker:
        mock_ticker_instance = MagicMock()
        mock_ticker_instance.news = mock_news
        mock_ticker.return_value = mock_ticker_instance

        response_str = fetch_unstructured_sentiment("AAPL", "EQUITY")
        response = json.loads(response_str)

        assert response["symbol"] == "AAPL"
        assert response["asset_class"] == "EQUITY"
        assert response["count"] == 2
        assert len(response["headlines"]) == 2
        assert response["headlines"][0]["title"] == "Black Swan Event Looming"
        assert response["headlines"][1]["publisher"] == "Reuters"
        assert "timestamp_utc" in response

def test_fetch_unstructured_sentiment_empty_fallback():
    """
    Test fetch_unstructured_sentiment fallback when news headlines list is empty.
    """
    with patch.object(mock_yf, "Ticker") as mock_ticker:
        mock_ticker_instance = MagicMock()
        mock_ticker_instance.news = []
        mock_ticker.return_value = mock_ticker_instance

        response_str = fetch_unstructured_sentiment("EURUSD", "FOREX")
        response = json.loads(response_str)

        assert response["symbol"] == "EURUSD"
        assert response["status"] == "NO_DATA"
        assert "No recent headlines found" in response["message"]
        assert response["headlines"] == []

def test_fetch_unstructured_sentiment_error_path():
    """
    Test fetch_unstructured_sentiment except block when an exception occurs inside the try block.
    """
    with patch.object(mock_yf, "Ticker", side_effect=Exception("API rate limit exceeded")):
        response_str = fetch_unstructured_sentiment("TSLA", "EQUITY")
        response = json.loads(response_str)

        assert response["status"] == "ERROR"
        assert "Sentiment Fetch Failed" in response["message"]
        assert "API rate limit exceeded" in response["message"]
