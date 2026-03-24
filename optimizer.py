import itertools
import pandas as pd

from backtest import run_backtest
from scoring import decision_logic_22  # imported for completeness, not directly used


def optimize_strategy(stock):

    score_thresholds = [14, 15, 16, 17]
    atr_multipliers = [1.0, 1.2, 1.5]
    reward_multipliers = [1.5, 2.0, 2.5]

    results = []

    combinations = list(
        itertools.product(score_thresholds, atr_multipliers, reward_multipliers)
    )

    print(f"Testing {len(combinations)} parameter combinations...\n")

    for threshold, atr_mult, reward_mult in combinations:

        metrics = run_backtest(
            stock,
            threshold=threshold,
            atr_multiplier=atr_mult,
            reward_multiplier=reward_mult,
            return_metrics=True,
        )

        if metrics:
            results.append(
                {
                    "threshold": threshold,
                    "atr_multiplier": atr_mult,
                    "reward_multiplier": reward_mult,
                    "net_return": metrics["net_return"],
                    "profit_factor": metrics["profit_factor"],
                    "win_rate": metrics["win_rate"],
                    "max_drawdown": metrics["max_drawdown"],
                }
            )

    df_results = pd.DataFrame(results)

    if df_results.empty:
        print("No valid results.")
        return

    df_results.sort_values(
        by=["profit_factor", "net_return"], ascending=False, inplace=True
    )

    print("\n===== TOP 5 CONFIGURATIONS =====\n")
    print(df_results.head(5))

    return df_results
