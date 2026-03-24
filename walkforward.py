import pandas as pd

from optimizer import optimize_strategy
from backtest import run_backtest


def walk_forward_test(stock, interval="1h"):

    print("\nRunning Walk-Forward Validation...\n")

    optimized_df = optimize_strategy(stock)

    if optimized_df is None or optimized_df.empty:
        print("Optimization failed.")
        return

    best = optimized_df.iloc[0]

    threshold = best["threshold"]
    atr_mult = best["atr_multiplier"]
    reward_mult = best["reward_multiplier"]

    print("\nBest Training Parameters Found:")
    print("Threshold:", threshold)
    print("ATR Multiplier:", atr_mult)
    print("Reward Multiplier:", reward_mult)

    metrics = run_backtest(
        stock,
        threshold=threshold,
        atr_multiplier=atr_mult,
        reward_multiplier=reward_mult,
        return_metrics=True,
    )

    print("\n===== OUT-OF-SAMPLE TEST RESULT =====")
    print(metrics)
