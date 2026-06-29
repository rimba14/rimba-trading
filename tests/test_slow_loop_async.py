import sys
from unittest.mock import MagicMock, patch

# Mock heavy dependencies and imports that fail on Linux/Missing pkgs
sys.modules['MetaTrader5'] = MagicMock()
sys.modules['torch'] = MagicMock()
sys.modules['arcticdb'] = MagicMock()
sys.modules['xgboost'] = MagicMock()
sys.modules['shap'] = MagicMock()
sys.modules['statsmodels'] = MagicMock()
sys.modules['statsmodels.tsa.stattools'] = MagicMock()
sys.modules['statsmodels.tsa.seasonal'] = MagicMock()
sys.modules['dynamic_instrument_router'] = MagicMock()
sys.modules['gitagent_sigproc'] = MagicMock()
sys.modules['kronos_bridge'] = MagicMock()
sys.modules['rl_agents.oxford_ddqn'] = MagicMock()
sys.modules['timesfm_bridge'] = MagicMock()
sys.modules['gitagent_utils'] = MagicMock()
sys.modules['gitagent_bars'] = MagicMock()
sys.modules['gitagent_memory'] = MagicMock()
sys.modules['feature_engineering'] = MagicMock()
sys.modules['gitagent_mixts'] = MagicMock()
sys.modules['pre_execution_gate'] = MagicMock()
sys.modules['mt5_bridge'] = MagicMock()
sys.modules['agent_quarantine'] = MagicMock()
sys.modules['git_arctic'] = MagicMock()
sys.modules['wasserstein_regime_cluster'] = MagicMock()
sys.modules['gitagent_hmm'] = MagicMock()
sys.modules['alpha_combiner'] = MagicMock()
sys.modules['gitagent_elo_registry'] = MagicMock()
sys.modules['dotenv'] = MagicMock()
sys.modules['fastapi_sniper'] = MagicMock()
sys.modules['fastapi'] = MagicMock()

import asyncio
import pytest
import time
import numpy as np

# Prevent sentinel_slow_loop from doing things on import
with patch('pathlib.Path.mkdir'):
    with patch('builtins.open', MagicMock()):
        import sentinel_slow_loop

@pytest.mark.asyncio
async def test_process_matrix_parallel_non_blocking():
    watchlist = ["SYM1", "SYM2", "SYM3"]

    # Reset mocks
    sentinel_slow_loop.mt5.copy_rates_from_pos = MagicMock()
    sentinel_slow_loop.mt5.copy_rates_from_pos.return_value = [MagicMock()]

    # Mock sigproc.get_tick_dataframe to always return None to force 5 attempts (4s sleep)
    sentinel_slow_loop.sigproc.get_tick_dataframe = MagicMock(return_value=None)
    # Also mock MT5 copy_rates for the M1 fallback to return None
    sentinel_slow_loop.mt5.copy_rates_from_pos.return_value = None

    sentinel_slow_loop.HALT_PATH = MagicMock()
    sentinel_slow_loop.HALT_PATH.exists.return_value = False
    sentinel_slow_loop._arctic_read = MagicMock(return_value=None)
    sentinel_slow_loop._arctic_write = MagicMock()
    sentinel_slow_loop.push_to_orchestrator = MagicMock()
    sentinel_slow_loop.feat_eng.compute_cross_sectional_ranks.return_value = {}

    # Time the execution
    start = time.time()
    await sentinel_slow_loop.process_matrix_parallel(watchlist)
    end = time.time()

    duration = end - start
    print(f"Async execution duration: {duration:.2f}s")

    # Each asset takes 4 seconds of sleep (5 attempts).
    # Since _pre_scan_watchlist is now parallel, it should take ~4s.
    # Stage 1 also takes ~4s.
    # Total should be ~8s + overhead.
    # If sequential, it would be (3*4) + (3*4) = 24s.

    assert duration < 12.0
    assert duration >= 4.0
