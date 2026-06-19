import sys
from unittest.mock import MagicMock, patch

# Mock modules that have heavy dependencies or are missing in the environment
mock_mt5 = MagicMock()
sys.modules["MetaTrader5"] = mock_mt5
sys.modules["openai"] = MagicMock()
sys.modules["anthropic"] = MagicMock()
sys.modules["google.generativeai"] = MagicMock()
sys.modules["groq"] = MagicMock()

import pytest
import pandas as pd
import main

@pytest.fixture
def mock_agents():
    with patch("main.RiskAgent") as mock_risk, \
         patch("main.StrategyAgent") as mock_strategy, \
         patch("main.TradingAgent") as mock_trading, \
         patch("main.Account") as mock_account, \
         patch("main.n") as mock_n:

        # Setup mock account
        mock_acc_inst = MagicMock()
        mock_acc_inst.address = "0xTestAddress"
        mock_account.from_key.return_value = mock_acc_inst

        # Setup mock agents instances
        mock_risk_inst = mock_risk.return_value
        mock_strategy_inst = mock_strategy.return_value
        mock_trading_inst = mock_trading.return_value

        yield {
            "risk": mock_risk_inst,
            "strategy": mock_strategy_inst,
            "trading": mock_trading_inst,
            "n": mock_n,
            "account": mock_acc_inst
        }

def test_initialize(mock_agents):
    with patch("main.load_dotenv"), patch("os.getenv", return_value="0x123"):
        main.initialize()
        assert main.ACCOUNT_ADDRESS == "0xTestAddress"
        assert main.risk_agent is not None
        assert main.strategy_agent is not None
        assert main.trading_agent is not None

def test_bot_cycle_in_position(mock_agents):
    # Setup state
    main.account = mock_agents["account"]
    main.ACCOUNT_ADDRESS = "0xTestAddress"
    main.risk_agent = mock_agents["risk"]
    main.strategy_agent = mock_agents["strategy"]
    main.trading_agent = mock_agents["trading"]

    # Mock being in position
    mock_agents["n"].get_position.return_value = {"in_pos": True, "long": True, "pnl_pct": 2.5}

    main.bot_cycle()

    mock_agents["n"].pnl_close.assert_called_once()
    mock_agents["strategy"].run.assert_not_called()

def test_bot_cycle_no_signal(mock_agents):
    main.account = mock_agents["account"]
    main.ACCOUNT_ADDRESS = "0xTestAddress"
    main.risk_agent = mock_agents["risk"]
    main.strategy_agent = mock_agents["strategy"]
    main.trading_agent = mock_agents["trading"]

    mock_agents["n"].get_position.return_value = {"in_pos": False}
    mock_agents["strategy"].run.return_value = ("HOLD", "No signal")

    main.bot_cycle()

    mock_agents["n"].cancel_all_orders.assert_called_once()
    mock_agents["risk"].check_trade.assert_not_called()

def test_bot_cycle_risk_blocked(mock_agents):
    main.account = mock_agents["account"]
    main.ACCOUNT_ADDRESS = "0xTestAddress"
    main.risk_agent = mock_agents["risk"]
    main.strategy_agent = mock_agents["strategy"]
    main.trading_agent = mock_agents["trading"]

    mock_agents["n"].get_position.return_value = {"in_pos": False}
    mock_agents["strategy"].run.return_value = ("BUY", "Strong trend")
    mock_agents["risk"].check_trade.return_value = (False, "Too much heat")

    main.bot_cycle()

    mock_agents["trading"].analyze.assert_not_called()

def test_bot_cycle_ai_disagree(mock_agents):
    main.account = mock_agents["account"]
    main.ACCOUNT_ADDRESS = "0xTestAddress"
    main.risk_agent = mock_agents["risk"]
    main.strategy_agent = mock_agents["strategy"]
    main.trading_agent = mock_agents["trading"]

    mock_agents["n"].get_position.return_value = {"in_pos": False}
    mock_agents["strategy"].run.return_value = ("BUY", "Strong trend")
    mock_agents["risk"].check_trade.return_value = (True, "Pass")
    mock_agents["n"].get_ohlcv.return_value = pd.DataFrame()
    mock_agents["trading"].analyze.return_value = {"decision": "HOLD", "confidence": 0.1, "reasoning": "Unclear"}

    main.bot_cycle()

    mock_agents["n"].limit_order.assert_not_called()

def test_bot_cycle_execution(mock_agents):
    main.account = mock_agents["account"]
    main.ACCOUNT_ADDRESS = "0xTestAddress"
    main.risk_agent = mock_agents["risk"]
    main.strategy_agent = mock_agents["strategy"]
    main.trading_agent = mock_agents["trading"]

    mock_agents["n"].get_position.return_value = {"in_pos": False}
    mock_agents["strategy"].run.return_value = ("BUY", "Strong trend")
    mock_agents["risk"].check_trade.return_value = (True, "Pass")
    mock_agents["n"].get_ohlcv.return_value = pd.DataFrame()
    mock_agents["trading"].analyze.return_value = {"decision": "BUY", "confidence": 0.9, "reasoning": "Looks good"}
    mock_agents["n"].ask_bid.return_value = (50001, 50000)
    mock_agents["n"].adjust_leverage_usd_size.return_value = (5, 0.1)

    main.bot_cycle()

    mock_agents["n"].limit_order.assert_called_once_with(
        main.SYMBOL, True, 0.1, 50000, False, mock_agents["account"]
    )

def test_run_bot_loop(mock_agents):
    with patch("main.initialize") as mock_init, \
         patch("main.bot_cycle") as mock_cycle, \
         patch("main.schedule") as mock_sched, \
         patch("main.time.sleep", side_effect=KeyboardInterrupt):

        main.ACCOUNT_ADDRESS = None
        main.run_bot()

        mock_init.assert_called_once()
        mock_cycle.assert_called_once()
        mock_sched.every.assert_called_once_with(1)
        mock_sched.run_pending.assert_called()
