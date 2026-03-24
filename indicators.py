import pandas_ta as ta


def apply_indicators(df):

    df = df.copy()

    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    df["EMA20"] = ta.ema(close, length=20)
    df["EMA50"] = ta.ema(close, length=50)
    df["EMA200"] = ta.ema(close, length=200)

    df["RSI"] = ta.rsi(close, length=14)

    macd = ta.macd(close)
    if macd is not None and not macd.empty:
        macd_cols = [c for c in macd.columns if str(c).startswith("MACD_")]
        if macd_cols:
            df["MACD"] = macd[macd_cols[0]]
        else:
            df["MACD"] = macd.iloc[:, 0]
    else:
        df["MACD"] = 0

    df["ATR"] = ta.atr(high, low, close)

    bb = ta.bbands(close, length=20)
    if bb is not None and not bb.empty:
        upper_cols = [c for c in bb.columns if str(c).startswith("BBU_")]
        lower_cols = [c for c in bb.columns if str(c).startswith("BBL_")]
        if upper_cols and lower_cols:
            df["BB_UPPER"] = bb[upper_cols[0]]
            df["BB_LOWER"] = bb[lower_cols[0]]

    df.dropna(inplace=True)

    return df
