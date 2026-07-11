import os
import sys
from unittest.mock import MagicMock, patch

# Mock modules that we cannot load or do not want to load during basic unit tests
sys.modules["requests"] = MagicMock()
sys.modules["py_clob_client_v2"] = MagicMock()
sys.modules["py_clob_client_v2.client"] = MagicMock()
sys.modules["py_clob_client_v2.clob_types"] = MagicMock()
sys.modules["noaa_mexico_adapter"] = MagicMock()
sys.modules["accuweather_adapter"] = MagicMock()
sys.modules["open_meteo_adapter"] = MagicMock()

# Ensure we can import modules from NASA_POLYMARKET
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../NASA_POLYMARKET")))

@patch("execution_logic.ClobClient")
def test_mexico_strategy_env_loading(mock_clob_client):
    # Set custom values in environment variables
    custom_yes = "99999999999999999999999999999999999999999999999999999999999999999999999999999"
    custom_no = "11111111111111111111111111111111111111111111111111111111111111111111111111111"
    custom_threshold = "25.5"

    with patch.dict(os.environ, {
        "MEXICO_YES_TOKEN": custom_yes,
        "MEXICO_NO_TOKEN": custom_no,
        "MEXICO_TEMP_THRESHOLD": custom_threshold
    }):
        # Clear module from cache if it was already imported in a previous test
        if "mexico_strategy" in sys.modules:
            del sys.modules["mexico_strategy"]
        from mexico_strategy import MexicoWeatherStrategy
        strat = MexicoWeatherStrategy()
        assert strat.yes_token == custom_yes
        assert strat.no_token == custom_no
        assert strat.temp_threshold == 25.5

@patch("execution_logic.ClobClient")
def test_mexico_strategy_fallbacks(mock_clob_client):
    # Clean the environment variables to check fallback behavior
    with patch.dict(os.environ, {}, clear=True):
        # Clear module from cache if it was already imported in a previous test
        if "mexico_strategy" in sys.modules:
            del sys.modules["mexico_strategy"]
        from mexico_strategy import MexicoWeatherStrategy
        strat = MexicoWeatherStrategy()
        assert strat.yes_token == "34126062999425736948029384257632445347548239157449010449157184364086557615775"
        assert strat.no_token == "17944529757142138818442022713093530061624279168288060812506304230559869068518"
        assert strat.temp_threshold == 21.0
