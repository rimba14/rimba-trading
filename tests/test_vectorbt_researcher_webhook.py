import pytest
from unittest.mock import patch, MagicMock
import sys

# Mock vectorbt as it's a heavy dependency and not needed for this test
sys.modules['vectorbt'] = MagicMock()

from agents.vectorbt_researcher_mcp import send_research_webhook, DISCORD_WEBHOOK

@patch('requests.post')
def test_send_research_webhook_success(mock_post):
    """Test that send_research_webhook calls requests.post with correct parameters."""
    symbol = "BTCUSD"
    config = "(10, 50)"
    sharpe = 1.556
    total_ret = 0.2543

    send_research_webhook(symbol, config, sharpe, total_ret)

    # Expected payload
    expected_payload = {
        "embeds": [{
            "title": f"🔬 QUANT RESEARCH: New Edge Detected",
            "description": f"**Symbol:** `{symbol}`\n**Config:** `{config}`\n**Sharpe:** `1.56`\n**Return:** `25.43%`",
            "color": 0x3498DB,
            "footer": {"text": "Adaptive Sentinel v15.1 | VectorBT Engine"}
        }]
    }

    mock_post.assert_called_once_with(
        DISCORD_WEBHOOK,
        json=expected_payload,
        timeout=10
    )

@patch('requests.post')
def test_send_research_webhook_error_handling(mock_post):
    """Test that send_research_webhook handles exceptions gracefully."""
    mock_post.side_effect = Exception("Connection Error")

    # This should not raise an exception because of the try...except block in the function
    try:
        send_research_webhook("EURUSD", "config", 1.0, 0.1)
    except Exception as e:
        pytest.fail(f"send_research_webhook raised {type(e).__name__} unexpectedly!")

    mock_post.assert_called_once()
