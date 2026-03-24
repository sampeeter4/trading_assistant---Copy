def breakout_check(data, direction):
    """
    Required fields:
    - close
    - resistance
    - support
    - volume
    - avg_volume
    - rsi
    - candle_body
    - candle_range
    """

    close = data.get("close")
    resistance = data.get("resistance")
    support = data.get("support")
    volume = data.get("volume")
    avg_volume = data.get("avg_volume")
    rsi = data.get("rsi")
    candle_body = data.get("candle_body")
    candle_range = data.get("candle_range")

    if None in [
        close,
        resistance,
        support,
        volume,
        avg_volume,
        rsi,
        candle_body,
        candle_range,
    ]:
        return False, "Missing breakout data"

    # Strong candle check (body at least 60% of range)
    if candle_range == 0 or (candle_body / candle_range) < 0.6:
        return False, "Weak breakout candle"

    # BUY breakout
    if direction == "BUY":
        if close > resistance and volume >= avg_volume * 1.8 and 55 <= rsi <= 70:
            return True, "Valid bullish breakout"
        return False, "No valid bullish breakout"

    # SELL breakout
    if direction == "SELL":
        if close < support and volume >= avg_volume * 1.8 and 30 <= rsi <= 45:
            return True, "Valid bearish breakout"
        return False, "No valid bearish breakout"

    return False, "Invalid direction"
