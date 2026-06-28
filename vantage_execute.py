import os
import sys
import time
import json
import MetaTrader5 as mt5

# Add paths to make sure we can import other gitagent modules if needed
sys.path.append(r"C:\Users\ADMIN\.antigravity\rimba-trading")
sys.path.append(r"C:\Sentinel_Project")

# State bridge directories
STATE_DIR = r"C:\Sentinel_Project\data"
if not os.path.exists(STATE_DIR):
    STATE_DIR = r"C:\Users\ADMIN\.antigravity\rimba-trading\data"
CONSENSUS_FILE = os.path.join(STATE_DIR, "consensus_state.json")

def execute_order(symbol, direction, volume=0.01):
    """Sends a direct execution request to the MT5 Terminal."""
    # Severed autonomous trigger for HITL mandate
    print(f"[HITL_ENFORCED] Autonomous order execution BLOCKED for {symbol} {direction}. Order routing is deprecated.")
    return False

def main():
    print("[FAST_LOOP] Starting 1-second Vantage Execution Order Router...")
    if not mt5.initialize():
        print("[FAST_LOOP_ERR] MT5 initialization failed.")
        sys.exit(1)
        
    last_processed_ts = 0
    
    while True:
        try:
            if not os.path.exists(CONSENSUS_FILE):
                time.sleep(1)
                continue
                
            # Read consensus state from disk
            with open(CONSENSUS_FILE, "r") as f:
                consensus = json.load(f)
                
            timestamp = consensus.get("timestamp", 0)
            
            # Only process fresh signals
            if timestamp > last_processed_ts:
                # Enforce freshness threshold (must be less than 5 seconds old)
                age = time.time() - timestamp
                if age < 5.0:
                    signals = consensus.get("signals", {})
                    for symbol, action in signals.items():
                        if action in ["BUY", "SELL"]:
                            # 1. Duplicate Guard check
                            open_positions = mt5.positions_get(symbol=symbol)
                            if open_positions:
                                print(f"[DUPLICATE_GUARD] Blocked duplicate signal {action} for {symbol}.")
                                continue
                                
                            # 2. Execute order
                            execute_order(symbol, action)
                            
                last_processed_ts = timestamp
                
        except Exception as e:
            print(f"[FAST_LOOP_ERR] Error in Vantage execution router: {e}")
            
        time.sleep(1)
        
    mt5.shutdown()

if __name__ == "__main__":
    main()
