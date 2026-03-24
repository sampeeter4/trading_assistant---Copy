def calculate_risk_levels(data, direction, capital=100000, risk_percent=0.01):
    """
    Required fields:
    - close
    - swing_low
    - swing_high
    """

    entry = data.get("close")

    if direction == "BUY":
        stop_loss = data.get("swing_low")
    else:
        stop_loss = data.get("swing_high")

    if entry is None or stop_loss is None:
        return None, "Missing stop loss data"

    risk = abs(entry - stop_loss)

    if risk <= 0:
        return None, "Invalid risk calculation"

    target1_multiplier = data.get("target1_multiplier", 1.5)
    target2_multiplier = data.get("target2_multiplier", 2)

    # Targets
    if direction == "BUY":
        target1 = entry + (risk * target1_multiplier)
        target2 = entry + (risk * target2_multiplier)
    else:
        target1 = entry - (risk * target1_multiplier)
        target2 = entry - (risk * target2_multiplier)

    # Risk Reward check
    rr = (abs(target2 - entry)) / risk

    if rr < 1.8:
        return None, "Risk reward below acceptable threshold"

    # Position sizing
    position_size = (capital * risk_percent) / risk

    return {
        "entry": entry,
        "stop_loss": stop_loss,
        "target1": target1,
        "target2": target2,
        "risk_reward": round(rr, 2),
        "position_size": round(position_size, 2),
    }, "Risk calculation successful"
