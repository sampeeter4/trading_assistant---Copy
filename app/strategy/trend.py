def trend_alignment(data):
    """
    Required fields:
    - ema20
    - ema50
    - price
    - vwap
    """

    ema20 = data.get("ema20")
    ema50 = data.get("ema50")
    price = data.get("price")
    vwap = data.get("vwap")

    if ema20 is None or ema50 is None or price is None or vwap is None:
        return "NONE", "Missing trend data"

    # BUY condition
    if ema20 > ema50 and price > vwap:
        return "BUY", "Bullish trend alignment"

    # SELL condition
    if ema20 < ema50 and price < vwap:
        return "SELL", "Bearish trend alignment"

    return "NONE", "No clear trend alignment"
