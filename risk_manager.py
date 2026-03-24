def daily_loss_guard(daily_pnl, max_daily_loss_percent, capital):
    """Check if trading should continue based on today's PnL.

    Returns False if daily loss limit is breached.
    """

    max_loss = capital * (max_daily_loss_percent / 100)

    if daily_pnl <= -max_loss:
        return False
    return True


def drawdown_guard(current_equity, peak_equity, max_dd_percent):
    """Check if max allowed drawdown from the equity peak is breached.

    Returns False if account drawdown exceeds limit.
    """

    if peak_equity <= 0:
        return False

    drawdown = (current_equity - peak_equity) / peak_equity * 100

    if drawdown <= -max_dd_percent:
        return False
    return True


def exposure_guard(open_positions, max_positions):
    """Limit the number of simultaneous open positions.

    open_positions can be a list of active trades.
    """

    if len(open_positions) >= max_positions:
        return False
    return True


def volatility_filter(current_atr, atr_average):
    """Block trading when volatility is abnormally high.

    Returns False if current ATR is more than 2x its average.
    """

    if current_atr > atr_average * 2:
        return False
    return True
