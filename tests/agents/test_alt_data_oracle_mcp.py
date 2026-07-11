import sys
import os
import json
from unittest.mock import MagicMock, patch

# Mock FastMCP and yfinance before importing the module
sys.modules['mcp'] = MagicMock()
sys.modules['mcp.server'] = MagicMock()
sys.modules['mcp.server.fastmcp'] = MagicMock()
sys.modules['yfinance'] = MagicMock()

fast_mcp_mock = MagicMock()
def mock_tool(*args, **kwargs):
    def decorator(func):
        return func
    return decorator
fast_mcp_mock.FastMCP.return_value.tool = mock_tool
sys.modules['mcp.server.fastmcp'].FastMCP = fast_mcp_mock.FastMCP

# Add root directory to path to allow importing from agents/
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))

from agents.alt_data_oracle_mcp import fetch_unstructured_sentiment

def test_fetch_unstructured_sentiment_happy_path():
    # Arrange
    symbol = "AAPL"
    asset_class = "Equity"
    mock_news = [
        {
            "title": f"Headline {i}",
            "publisher": f"Publisher {i}",
            "link": f"https://example.com/{i}",
            "providerPublishTime": 1000 + i,
            "type": "STORY"
        }
        for i in range(30) # generate 30 items to verify limit of 25 is enforced
    ]

    with patch("agents.alt_data_oracle_mcp.yf.Ticker") as mock_ticker_class:
        mock_ticker_instance = MagicMock()
        mock_ticker_instance.news = mock_news
        mock_ticker_class.return_value = mock_ticker_instance

        # Act
        result_json = fetch_unstructured_sentiment(symbol, asset_class)
        result = json.loads(result_json)

        # Assert
        assert "symbol" in result
        assert result["symbol"] == symbol
        assert result["asset_class"] == asset_class
        assert result["count"] == 25
        assert len(result["headlines"]) == 25
        assert result["headlines"][0]["title"] == "Headline 0"
        assert result["headlines"][24]["title"] == "Headline 24"
        assert "timestamp_utc" in result

def test_fetch_unstructured_sentiment_no_news_fallback():
    # Arrange
    symbol = "EURUSD"
    asset_class = "Forex"

    with patch("agents.alt_data_oracle_mcp.yf.Ticker") as mock_ticker_class:
        mock_ticker_instance = MagicMock()
        mock_ticker_instance.news = []
        mock_ticker_class.return_value = mock_ticker_instance

        # Act
        result_json = fetch_unstructured_sentiment(symbol, asset_class)
        result = json.loads(result_json)

        # Assert
        assert "symbol" in result
        assert result["symbol"] == symbol
        assert result["status"] == "NO_DATA"
        assert "No recent headlines found" in result["message"]
        assert result["headlines"] == []

def test_fetch_unstructured_sentiment_error_path():
    # Arrange
    symbol = "FAIL"
    asset_class = "Crypto"
    error_message = "API Connection Timeout"

    with patch("agents.alt_data_oracle_mcp.yf.Ticker", side_effect=Exception(error_message)):
        # Act
        result_json = fetch_unstructured_sentiment(symbol, asset_class)
        result = json.loads(result_json)

        # Assert
        assert result["status"] == "ERROR"
        assert error_message in result["message"]
        assert "Sentiment Fetch Failed" in result["message"]
