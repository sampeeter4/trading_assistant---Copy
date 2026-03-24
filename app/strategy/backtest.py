def run_backtest(historical_data, capital=100000, risk_percent=0.01):
    """
    historical_data: list of candle data dictionaries
    Each item must contain all required strategy fields.
    """

    from .engine import generate_signal

    results = []
    wins = 0
    losses = 0
    total_r = 0
    total_win_r = 0
    equity_r = 0
    peak_r = 0
    max_drawdown_r = 0

    for data in historical_data:
        signal = generate_signal(data)

        if signal.get("signal") not in ["BUY", "SELL", "STRONG_BUY", "STRONG_SELL"]:
            continue

        entry = signal["entry"]
        stop = signal["stop_loss"]
        target = signal["target2"]

        direction = "BUY" if "BUY" in signal["signal"] else "SELL"

        # Simulate next candle hit
        high = data.get("next_high")
        low = data.get("next_low")

        if high is None or low is None:
            continue

        trade_r = 0
        trade_result = "OPEN"

        if direction == "BUY":
            if low <= stop:
                losses += 1
                trade_r = -1
                trade_result = "LOSS"
            elif high >= target:
                wins += 1
                trade_r = 2
                trade_result = "WIN"
        else:
            if high >= stop:
                losses += 1
                trade_r = -1
                trade_result = "LOSS"
            elif low <= target:
                wins += 1
                trade_r = 2
                trade_result = "WIN"

        if trade_result == "OPEN":
            continue

        total_r += trade_r
        if trade_result == "WIN":
            total_win_r += trade_r
        equity_r += trade_r
        peak_r = max(peak_r, equity_r)
        max_drawdown_r = min(max_drawdown_r, equity_r - peak_r)

        results.append(
            {
                "signal": signal["signal"],
                "direction": direction,
                "entry": entry,
                "stop_loss": stop,
                "target2": target,
                "result": trade_result,
                "r_multiple": trade_r,
            }
        )

    total_trades = wins + losses
    win_rate = (wins / total_trades * 100) if total_trades > 0 else 0
    expectancy = total_r / total_trades if total_trades > 0 else 0
    avg_rr = (total_win_r / wins) if wins > 0 else 0
    max_drawdown_pct = (
        (abs(max_drawdown_r) / (capital * risk_percent)) * 100 if capital > 0 else 0
    )

    return {
        "total_trades": total_trades,
        "wins": wins,
        "losses": losses,
        "win_rate": round(win_rate, 2),
        "expectancy_R": round(expectancy, 2),
        "average_R_per_win": round(avg_rr, 2),
        "max_drawdown_R": round(abs(max_drawdown_r), 2),
        "max_drawdown_percent_of_risk_unit": round(max_drawdown_pct, 2),
        "results": results,
    }
