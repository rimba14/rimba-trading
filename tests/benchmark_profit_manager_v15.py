import sys
import os
import time
import pandas as pd
from unittest.mock import MagicMock

# Set up path and imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import git_arctic

def setup_dummy_data(lib, symbols):
    """Writes dummy kronos and hmm data for a list of symbols."""
    for symbol in symbols:
        k_df = pd.DataFrame({'kronos_prob': [0.6], 'base_atr': [0.0015]})
        h_df = pd.DataFrame({'state': ['BULL']})
        lib.write(f"{symbol}_kronos", k_df)
        lib.write(f"{symbol}_hmm", h_df)

def measure_baseline(lib, symbols):
    """Measures sequential reads (the original N+1 implementation)."""
    start_time = time.perf_counter()
    results = {}
    for symbol in symbols:
        try:
            k_item = lib.read(f"{symbol}_kronos")
            h_item = lib.read(f"{symbol}_hmm")
            if k_item and h_item:
                k_data = k_item.data.iloc[-1]
                h_data = h_item.data.iloc[-1]
                results[symbol] = {
                    "kronos_conviction": float(k_data.get('kronos_prob', 0.5)),
                    "hmm_state": str(h_data.get('state', 'RANGE')),
                    "base_atr": float(k_data.get('base_atr', 0.0))
                }
        except Exception as e:
            pass
    duration = time.perf_counter() - start_time
    return duration, results

def measure_optimized(lib, symbols):
    """Measures optimized batch reads."""
    start_time = time.perf_counter()
    results = {}

    keys = []
    for sym in symbols:
        keys.append(f"{sym}_kronos")
        keys.append(f"{sym}_hmm")

    try:
        batch_res = lib.read_batch(keys)
        key_to_item = {k: res for k, res in zip(keys, batch_res) if res is not None and hasattr(res, 'data')}

        for sym in symbols:
            k_item = key_to_item.get(f"{sym}_kronos")
            h_item = key_to_item.get(f"{sym}_hmm")
            if k_item is not None and h_item is not None:
                k_data = k_item.data.iloc[-1]
                h_data = h_item.data.iloc[-1]
                results[sym] = {
                    "kronos_conviction": float(k_data.get('kronos_prob', 0.5)),
                    "hmm_state": str(h_data.get('state', 'RANGE')),
                    "base_atr": float(k_data.get('base_atr', 0.0))
                }
    except Exception as e:
        print(f"Batch read error in benchmark: {e}")

    duration = time.perf_counter() - start_time
    return duration, results

def main():
    print("--- Running Cache Optimization Benchmark ---")
    ac = git_arctic.get_arctic()
    if "benchmark_cache" in ac.list_libraries():
        ac.delete_library("benchmark_cache")
    ac.create_library("benchmark_cache")
    lib = ac["benchmark_cache"]

    try:
        for size in [5, 20, 50, 100]:
            symbols = [f"SYM_{i}" for i in range(size)]
            setup_dummy_data(lib, symbols)

            # Warmup
            _, _ = measure_baseline(lib, symbols)
            _, _ = measure_optimized(lib, symbols)

            # Measurements (average over multiple runs for precision)
            runs = 5
            baseline_durations = []
            opt_durations = []

            for _ in range(runs):
                t_base, res_base = measure_baseline(lib, symbols)
                t_opt, res_opt = measure_optimized(lib, symbols)

                # Sanity check results correctness
                assert len(res_base) == len(res_opt), f"Results length mismatch: {len(res_base)} vs {len(res_opt)}"
                baseline_durations.append(t_base)
                opt_durations.append(t_opt)

            avg_base = sum(baseline_durations) / runs
            avg_opt = sum(opt_durations) / runs
            speedup = avg_base / avg_opt if avg_opt > 0 else float('inf')

            print(f"\n[Asset Count: {size}]")
            print(f"  Baseline (Sequential): {avg_base * 1000:.3f} ms")
            print(f"  Optimized (Batch):     {avg_opt * 1000:.3f} ms")
            print(f"  Speedup:               {speedup:.2f}x")

    finally:
        ac.delete_library("benchmark_cache")
        print("\nCleaned up benchmark library.")

if __name__ == "__main__":
    main()
