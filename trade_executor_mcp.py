import MetaTrader5 as mt5
import os
import json
import time
import logging
import sys
from datetime import datetime

# Inject project path
sys.path.append(r"C:\Sentinel_Project")
import git_arctic
import gitagent_utils as utils

# Configure Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s [EXECUTOR_MCP] %(message)s')

# Constants
MAGIC_NUMBER = 142
KELLY_FRACTION = 0.25  # Quarter-Kelly
DEVIATION = 20

def get_asset_multiplier(symbol):
    """Returns ATR multiplier based on asset class. Queries ArcticDB for optimized values."""
    regime = utils.get_symbol_regime(symbol)
    
    # Directive 1 (The Sisyphus Cure): Query ArcticDB for Dynamic Multipliers
    try:
        store = git_arctic.get_arctic()
        if 'global_hyperparameters' in store.list_libraries():
            lib_hp = store['global_hyperparameters']
            hp_data = lib_hp.read(f"atr_mult_{regime}")
            if hp_data is not None and not hp_data.data.empty:
                optimized_val = float(hp_data.data.iloc[-1]['atr_multiplier'])
                logging.info(f"[ARCTIC] Using Dynamic ATR Multiplier for {regime}: {optimized_val}x")
                return optimized_val
    except Exception as e:
        logging.warning(f"Feature Store query failed: {e}. Using Constitutional defaults.")

    # Constitutional Defaults (Fallback)
    if regime == "FOREX_USD" or regime == "FOREX_CROSS":
        return 6.0
    elif regime in ["INDEX", "COMMODITY", "CRYPTO"]:
        return 4.0
    elif regime == "EQUITY":
        return 3.0
    return 4.0 # Default

def execute_trade(symbol, conviction, hmm_regime):
    """
    Absolute authority for trade execution.
    conviction: 0.0 to 1.0 (0.5 is neutral)
    """
    try:
        # Severed autonomous trigger for HITL mandate
        logging.critical(f"[HITL_ENFORCED] Autonomous trade execution BLOCKED for {symbol}. Order routing is deprecated.")
        return {
            "status": "error",
            "message": "AUTONOMOUS_EXECUTION_BLOCKED_HITL",
            "symbol": symbol,
            "direction": "BUY" if conviction > 0.5 else "SELL"
        }
    except Exception as e:
        logging.error(f"Execution Error: {e}")
        import traceback
        return {"status": "error", "message": str(e), "traceback": traceback.format_exc()}

if __name__ == "__main__":
    # Test script
    if len(sys.argv) > 3:
        sym = sys.argv[1]
        conv = float(sys.argv[2])
        reg = sys.argv[3]
        print(json.dumps(execute_trade(sym, conv, reg), indent=2))
    else:
        print("Usage: python trade_executor_mcp.py <symbol> <conviction> <hmm_regime>")
