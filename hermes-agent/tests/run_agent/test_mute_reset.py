
import pytest
from unittest.mock import MagicMock, patch
from run_agent import AIAgent

def _make_tool_defs(*names: str) -> list:
    return [
        {
            "type": "function",
            "function": {
                "name": n,
                "description": f"{n} tool",
                "parameters": {"type": "object", "properties": {}},
            },
        }
        for n in names
    ]

@pytest.fixture()
def agent():
    with (
        patch("run_agent.get_tool_definitions", return_value=_make_tool_defs("memory", "web_search")),
        patch("run_agent.check_toolset_requirements", return_value={}),
        patch("run_agent.OpenAI"),
    ):
        a = AIAgent(
            model="gpt-4o",
            api_key="test-key",
            base_url="https://api.openai.com/v1",
            quiet_mode=True,
            skip_context_files=True,
            skip_memory=True,
        )
        a.client = MagicMock()
        return a

def test_mute_post_response_reset_at_start_of_loop(agent):
    """Verify that _mute_post_response is reset to False at the start of run_conversation loop."""
    # Manually set it to True as if a prior turn was housekeeping
    agent._mute_post_response = True

    # Mock the API response to return a simple text response immediately
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = "Hello"
    mock_response.choices[0].message.tool_calls = None
    mock_response.choices[0].finish_reason = "stop"
    agent.client.chat.completions.create.return_value = mock_response

    # Run conversation
    agent.run_conversation("Hi")

    # It should have been reset to False during the loop
    assert agent._mute_post_response is False

def test_manual_mute_and_reset(agent):
    """Verify manual setting of the flag and its reset in run_conversation."""
    agent._mute_post_response = True

    mock_text = MagicMock()
    mock_text.choices = [MagicMock()]
    mock_text.choices[0].message.content = "Done."
    mock_text.choices[0].message.tool_calls = None
    mock_text.choices[0].finish_reason = "stop"
    agent.client.chat.completions.create.return_value = mock_text

    agent.run_conversation("test")
    assert agent._mute_post_response is False
