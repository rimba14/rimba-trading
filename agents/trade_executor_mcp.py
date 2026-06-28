import json
import logging
import sys
from typing import Dict, Any
from mcp.server.fastmcp import FastMCP
import MetaTrader5 as mt5

# Initialize the FastMCP server for Hermes
mcp = FastMCP("Sentinel Trade Executor")

# Inject project path
sys.path.append(r"C:\Sentinel_Project")
import gitagent_utils as utils

# --- RISK CONFIGURATION (Directive 2) ---
MAGIC_NUMBER = 142
KELLY_FRACTION = 0.25      # Quarter-Kelly Sizing (Mandatory Phase 4)
MAX_RISK_PER_TRADE = 0.02  # 2.0% Hard Risk Cap per trade
MAX_PORTFOLIO_HEAT = 0.20  # 20% Absolute Portfolio Risk
MAX_LEVERAGE_WALL = 10.0   # 10x Equity Margin Limit
MIN_CONVICTION_GATE = 0.82 # The Epistemic Gate (Directive 2)

DISCORD_WEBHOOK = "https://discord.com/api/webhooks/1496246026611458048/2ShGeHJjN-Z6XrydLjFy_hOz-iLWrqNHVfp3vanWHj7udTYXUGfglWvUdxJ0WqLyAK88"

class TradeNotifier:
    def __init__(self, webhook_url=DISCORD_WEBHOOK):
        self.webhook_url = webhook_url

    def _send_http_post(self, payload: Dict[str, Any]):
        if not self.webhook_url: return
        try:
            import requests
            requests.post(self.webhook_url, json=payload, timeout=10)
        except Exception as e:
            logging.error(f"Webhook Exception: {e}")

    def send_execution_alert(self, symbol: str, direction: str, volume: float, price: float, sl: float, hmm_state: str):
        emoji = "🟢" if direction == mt5.ORDER_TYPE_BUY else "🔴"
        dir_str = "BUY" if direction == mt5.ORDER_TYPE_BUY else "SELL"
        msg = (
            f"**{emoji} SENTINEL TRADE EXECUTED (v15.2)**\n"
            f"**Symbol:** {symbol}\n"
            f"**Action:** {dir_str}\n"
            f"**Volume:** {volume:.2f}\n"
            f"**Price:** {price:.5f}\n"
            f"**SL:** {sl:.5f}\n"
            f"**Regime:** {hmm_state}\n"
            f"🛡️ *Leverage & Epistemic Gates Passed*"
        )
        payload = {"content": msg}
        import threading
        threading.Thread(target=self._send_http_post, args=(payload,), daemon=True).start()

notifier = TradeNotifier()

def get_dynamic_risk_params():
    params = {
        "epistemic_gate": MIN_CONVICTION_GATE,
        "kelly_fraction": KELLY_FRACTION,
        "virtual_sl_multiplier": None
    }
    try:
        with open("C:/Sentinel_Project/dynamic_risk_params.json", "r") as f:
            data = json.load(f)
            if "epistemic_gate" in data: params["epistemic_gate"] = float(data["epistemic_gate"])
            if "kelly_fraction" in data: params["kelly_fraction"] = float(data["kelly_fraction"])
            if "virtual_sl_multiplier" in data: params["virtual_sl_multiplier"] = float(data["virtual_sl_multiplier"])
    except Exception:
        pass
    return params

def get_asset_multiplier(symbol):
    """
    Returns ATR multiplier based on asset class.
    Directive: Pulls from global_hyperparameters ArcticDB Feature Store if available.
    """
    params = get_dynamic_risk_params()
    if params["virtual_sl_multiplier"] is not None:
        return params["virtual_sl_multiplier"]

    regime = utils.get_symbol_regime(symbol)
    try:
        import git_arctic
        store = git_arctic.get_arctic()
        if 'global_hyperparameters' in store.list_libraries():
            lib = store['global_hyperparameters']
            # Try to read the most recent multiplier for this regime
            symbol_key = f"atr_mult_{regime}"
            if symbol_key in lib.list_symbols():
                data = lib.read(symbol_key).data
                return float(data.iloc[-1]['atr_multiplier'])
    except Exception as e:
        logging.error(f"Failed to pull hyperparameters from ArcticDB: {e}")

    # Fallback to hardcoded VectorBT-optimized multipliers
    if regime == "FOREX_USD" or regime == "FOREX_CROSS":
        return 6.0
    elif regime in ["INDEX", "COMMODITY", "CRYPTO"]:
        return 4.0
    elif regime == "EQUITY":
        return 3.0
    return 4.0

def calculate_kelly_lot_size(p: float, equity: float, sl_points: float, tick_value: float, tick_size: float, point: float) -> float:
    """
    Directive 2: Quarter-Kelly Sizing Calculation.
    f* = (p - (q/b)) * 0.25. Assuming b=1.5 for risk/reward.
    """
    params = get_dynamic_risk_params()
    
    p_val = p if p > 0.5 else (1.0 - p)
    q_val = 1.0 - p_val
    b = 1.5
    f_star = p_val - (q_val / b)
    
    # Apply the dynamic Kelly suppressing fraction
    f_star *= params["kelly_fraction"]
    
    # Hard Risk Cap (2.0%)
    f_star = min(f_star, MAX_RISK_PER_TRADE)
    risk_dollars = equity * f_star
    
    if sl_points <= 0: return 0.0
    
    # Convert risk to lots
    # Risk = Lots * sl_points * (tick_value / tick_size)
    point_val = tick_value / (tick_size / point)
    lots = risk_dollars / ((sl_points / point) * point_val + 1e-12)
    return lots

@mcp.tool()
def execute_trade(symbol: str, kronos_conviction: float, hmm_regime: str) -> str:
    """
    Hardened Trade Executor (Level 3).
    Enforces the Epistemic Gate, Quarter-Kelly Sizing, and Asset-Class ATR Shields.
    """
    try:
        # Severed autonomous trigger for HITL mandate
        logging.critical(f"[HITL_ENFORCED] Autonomous trade execution BLOCKED for {symbol}. Order routing is deprecated.")
        return json.dumps({
            "status": "REJECTED",
            "reason": "AUTONOMOUS_EXECUTION_BLOCKED_HITL",
            "symbol": symbol
        })
    except Exception as e:
        return json.dumps({"status": "ERROR", "message": str(e)})

if __name__ == "__main__":
    # Support for Direct CLI Execution (Emergency Fallback)
    if len(sys.argv) > 3:
        try:
            target_symbol = sys.argv[1]
            target_conv = float(sys.argv[2])
            target_regime = sys.argv[3]
            
            print(f"[CLI] Direct Execution Triggered for {target_symbol}")
            result = execute_trade(target_symbol, target_conv, target_regime)
            print(result)
        except Exception as e:
            print(json.dumps({"status": "ERROR", "message": str(e)}))
    else:
        # Run as MCP Server
        mcp.run()
