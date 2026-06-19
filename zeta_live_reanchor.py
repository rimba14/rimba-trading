import MetaTrader5 as mt5
import logging
from tp_placement_engine import TPPlacementEngine, StructuralLevelResolver
from profit_manager_v28_34 import OracleCache
from fastapi_sniper import execute_exit
import time

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("ZetaReanchor")

def _get_placement_engine():
    """Initializes and returns the TP Placement Engine."""
    oracle = OracleCache(ttl=300)
    level_resolver = StructuralLevelResolver(oracle)
    return TPPlacementEngine(oracle, level_resolver)

def _resolve_new_tp(engine, pos, direction):
    """Attempt to resolve a structural or binding ceiling TP as a fallback."""
    val = engine.validate_tp_placement(
        symbol=pos.symbol,
        entry=pos.price_open,
        sl=pos.sl,
        proposed_tp=pos.tp,
        direction=direction,
        use_structural_resolver=True
    )

    if val.structural_level:
        return val.structural_level.price
    elif val.binding_ceiling_price:
        return val.binding_ceiling_price
    return None

def _apply_tp_reanchor(pos, new_tp):
    """Sends the MT5 trade request to update TP."""
    logger.info(f"Force re-anchoring #{pos.ticket} {pos.symbol} TP to {new_tp:.5f} (was {pos.tp})")

    request = {
        "action": mt5.TRADE_ACTION_SLTP,
        "position": pos.ticket,
        "symbol": pos.symbol,
        "sl": pos.sl,
        "tp": new_tp
    }
    res = mt5.order_send(request)
    if res and res.retcode == mt5.TRADE_RETCODE_DONE:
        logger.info(f"#{pos.ticket} {pos.symbol} re-anchored successfully.")
    else:
        logger.error(f"#{pos.ticket} {pos.symbol} re-anchor failed: {res.retcode if res else 'None'}")

def _audit_and_fix_position(engine, pos):
    """Audits a single position and applies fixes if necessary."""
    direction = 1 if pos.type == mt5.ORDER_TYPE_BUY else -1

    logger.info(f"Auditing #{pos.ticket} {pos.symbol} (TP={pos.tp})")
    audit = engine.audit_open_position(
        symbol=pos.symbol,
        entry=pos.price_open,
        sl=pos.sl,
        current_tp=pos.tp,
        direction=direction
    )

    if audit.is_valid:
        logger.info(f"#{pos.ticket} {pos.symbol} is already compliant.")
        return

    # Law 4 (Crypto) Veto Handling
    if "CRYPTO" in (audit.rejection_reason or "").upper() or audit.asset_class.name == "CRYPTO":
        logger.warning(f"#{pos.ticket} {pos.symbol} failed ZETA crypto veto. Executing market close.")
        execute_exit(pos.ticket, pos.symbol, "ZETA_CRYPTO_VETO")
        return

    logger.warning(f"#{pos.ticket} {pos.symbol} failed ZETA validation: {audit.rejection_reason}")
    
    # For legacy positions, even if it fails Law 5 RR gate, we MUST re-anchor the TP!
    new_tp = _resolve_new_tp(engine, pos, direction)

    if new_tp:
        _apply_tp_reanchor(pos, new_tp)
    else:
        logger.warning(f"#{pos.ticket} {pos.symbol} could not resolve a fallback TP!")

def reanchor_all():
    """Main entry point for ZETA live re-alignment."""
    if not mt5.initialize():
        logger.error(f"MT5 Init failed, error code: {mt5.last_error()}")
        return

    try:
        logger.info("Starting ZETA live re-alignment...")
        
        engine = _get_placement_engine()
        positions = mt5.positions_get()

        if positions is None:
            logger.error("No positions found or error getting positions.")
            return

        for pos in positions:
            _audit_and_fix_position(engine, pos)

    except Exception as e:
        logger.exception(f"Unexpected error during re-alignment: {e}")
    finally:
        mt5.shutdown()
        logger.info("ZETA live re-alignment complete.")

if __name__ == "__main__":
    reanchor_all()
