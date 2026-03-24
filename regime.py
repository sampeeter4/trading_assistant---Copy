def detect_market_regime(df):

    latest = df.iloc[-1]

    ema_spread = abs(latest["EMA20"] - latest["EMA50"])
    atr_mean = df["ATR"].rolling(20).mean().iloc[-1]

    if latest["ATR"] > atr_mean * 1.5:
        return "High Volatility"

    if ema_spread > latest["ATR"]:
        return "Trending"

    return "Sideways"
