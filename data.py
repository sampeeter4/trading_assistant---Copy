import yfinance as yf
import pandas as pd
import pandas_ta as ta


def _flatten_columns(df):

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [str(c[0]) for c in df.columns]
    return df


# -------------------------------------------------
# 1️⃣ Fetch Intraday Data (5-minute default)
# -------------------------------------------------
def get_intraday_data(symbol: str, interval: str = "5m", period: str = "5d") -> pd.DataFrame:

    df = yf.download(
        symbol + ".NS",
        interval=interval,
        period=period,
        auto_adjust=True,
        progress=False,
    )

    if df.empty:
        raise ValueError("No intraday data found.")

    df = _flatten_columns(df)
    df = df.reset_index()

    return df


# -------------------------------------------------
# 2️⃣ Fetch Daily Data (for PDH/PDL)
# -------------------------------------------------
def get_daily_data(symbol: str, period: str = "3mo") -> pd.DataFrame:

    df = yf.download(
        symbol + ".NS",
        interval="1d",
        period=period,
        auto_adjust=True,
        progress=False,
    )

    if df.empty:
        raise ValueError("No daily data found.")

    df = _flatten_columns(df)
    df = df.reset_index()

    return df


# -------------------------------------------------
# 3️⃣ Apply All Required Indicators
# -------------------------------------------------
def apply_indicators(df: pd.DataFrame) -> pd.DataFrame:

    df = df.copy()

    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    # Moving Averages for trend context
    df["EMA_50"] = ta.ema(close, length=50)
    df["EMA_200"] = ta.ema(close, length=200)

    # ADX for trend strength
    adx = ta.adx(high, low, close, length=14)
    df["ADX"] = adx["ADX_14"] if adx is not None and not adx.empty else None

    # RSI
    df["RSI"] = ta.rsi(close, length=14)

    # MACD
    macd = ta.macd(close)
    if macd is not None and not macd.empty:
        df["MACD"] = macd.get("MACD_12_26_9", macd.iloc[:, 0])
        df["MACD_signal"] = macd.get("MACDs_12_26_9", macd.iloc[:, 1])
    else:
        df["MACD"] = 0
        df["MACD_signal"] = 0

    # Stochastic RSI
    stoch = ta.stochrsi(close)
    if stoch is not None and not stoch.empty:
        df["STOCH_RSI"] = stoch.get("STOCHRSIk_14_14_3_3", stoch.iloc[:, 0])

    # ATR
    df["ATR"] = ta.atr(high, low, close, length=14)

    # Bollinger Bands
    bb = ta.bbands(close, length=20)
    if bb is not None and not bb.empty:
        df["BB_upper"] = bb.get("BBU_20_2.0", bb.iloc[:, 0])
        df["BB_lower"] = bb.get("BBL_20_2.0", bb.iloc[:, 2])

    # VWAP
    if "Volume" in df.columns:
        df["VWAP"] = ta.vwap(high, low, close, df["Volume"])

    df = df.dropna()

    if df.empty:
        raise ValueError("Indicators caused empty dataframe.")

    return df


def fetch_multi_timeframe(symbol):

    df_5m = yf.download(symbol + ".NS", period="30d", interval="5m")
    df_15m = yf.download(symbol + ".NS", period="30d", interval="15m")

    df_5m = _flatten_columns(df_5m)
    df_15m = _flatten_columns(df_15m)

    return df_5m, df_15m

