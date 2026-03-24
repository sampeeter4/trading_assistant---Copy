def detect_market_mode(data):
    """
    data must contain:
    - adx
    - candle_range
    - avg_candle_range
    """

    # Sideways Market
    if data.get("adx", 0) < 18:
        return "SIDEWAYS"

    # Highly Volatile (News Spike Type)
    if data.get("candle_range", 0) > data.get("avg_candle_range", 1) * 2.5:
        return "VOLATILE"

    # Strong Trending
    if data.get("adx", 0) > 25:
        return "TRENDING"

    return "NORMAL"
