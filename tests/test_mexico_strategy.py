import os
import sys
from unittest.mock import patch, MagicMock

# Create and inject mocks for py_clob_client_v2 before any imports of mexico_strategy or execution_logic
mock_py_clob = MagicMock()
mock_py_clob_client = MagicMock()
mock_py_clob_types = MagicMock()

# Inject into sys.modules
sys.modules['py_clob_client_v2'] = mock_py_clob
sys.modules['py_clob_client_v2.client'] = mock_py_clob_client
sys.modules['py_clob_client_v2.clob_types'] = mock_py_clob_types

# Set up dummy structures for the imported classes/enums
mock_py_clob_client.ClobClient = MagicMock()
mock_py_clob_types.ApiCreds = MagicMock()
mock_py_clob_types.OrderArgs = MagicMock()
mock_py_clob.SignatureTypeV2 = MagicMock()
mock_py_clob.Side = MagicMock()
mock_py_clob.OrderType = MagicMock()

# Ensure NASA_POLYMARKET is in python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../NASA_POLYMARKET')))

@patch('execution_logic.PolyExecutionAgent')
@patch('noaa_mexico_adapter.NOAAMexicoAdapter')
@patch('accuweather_adapter.AccuWeatherAdapter')
@patch('open_meteo_adapter.OpenMeteoAdapter')
def test_mexico_strategy_fallback(mock_meteo, mock_accu, mock_noaa, mock_exec):
    # Ensure environment variables are clear
    with patch.dict(os.environ, {}):
        if "MEXICO_YES_TOKEN" in os.environ:
            del os.environ["MEXICO_YES_TOKEN"]
        if "MEXICO_NO_TOKEN" in os.environ:
            del os.environ["MEXICO_NO_TOKEN"]

        from mexico_strategy import MexicoWeatherStrategy
        strategy = MexicoWeatherStrategy()

        assert strategy.yes_token == "34126062999425736948029384257632445347548239157449010449157184364086557615775"
        assert strategy.no_token == "17944529757142138818442022713093530061624279168288060812506304230559869068518"

@patch('execution_logic.PolyExecutionAgent')
@patch('noaa_mexico_adapter.NOAAMexicoAdapter')
@patch('accuweather_adapter.AccuWeatherAdapter')
@patch('open_meteo_adapter.OpenMeteoAdapter')
def test_mexico_strategy_env_override(mock_meteo, mock_accu, mock_noaa, mock_exec):
    custom_yes = "custom_yes_token_12345"
    custom_no = "custom_no_token_67890"

    with patch.dict(os.environ, {"MEXICO_YES_TOKEN": custom_yes, "MEXICO_NO_TOKEN": custom_no}):
        from mexico_strategy import MexicoWeatherStrategy
        strategy = MexicoWeatherStrategy()

        assert strategy.yes_token == custom_yes
        assert strategy.no_token == custom_no
