from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd
import yfinance as yf


INTRADAY_INTERVALS = {"1m", "2m", "5m", "15m", "30m", "60m", "90m", "1h"}


def _flatten_columns(df: pd.DataFrame) -> pd.DataFrame:
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [str(col[0]).lower() for col in df.columns]
    else:
        df.columns = [str(col).lower() for col in df.columns]
    return df


def _normalize_symbol(symbol: str) -> str:
    clean = symbol.strip().upper()
    if not clean:
        raise ValueError("Symbol is required")
    return clean


def _download_history(
    ticker: str, interval: str, start_dt: datetime, end_dt_exclusive: datetime
) -> pd.DataFrame:
    if interval in INTRADAY_INTERVALS:
        # yfinance limits intraday downloads per request window; fetch in chunks.
        frames = []
        chunk_start = start_dt
        while chunk_start < end_dt_exclusive:
            chunk_end = min(chunk_start + timedelta(days=59), end_dt_exclusive)
            chunk = yf.download(
                ticker,
                start=chunk_start.strftime("%Y-%m-%d"),
                end=chunk_end.strftime("%Y-%m-%d"),
                interval=interval,
                auto_adjust=True,
                progress=False,
            )
            if not chunk.empty:
                frames.append(chunk)
            chunk_start = chunk_end

        if not frames:
            return pd.DataFrame()

        df = pd.concat(frames).sort_index()
        return df[~df.index.duplicated(keep="last")]

    return yf.download(
        ticker,
        start=start_dt.strftime("%Y-%m-%d"),
        end=end_dt_exclusive.strftime("%Y-%m-%d"),
        interval=interval,
        auto_adjust=True,
        progress=False,
    )


def fetch_historical_data(symbol, interval, start_date, end_date):
    start_dt = datetime.strptime(start_date, "%Y-%m-%d")
    end_dt = datetime.strptime(end_date, "%Y-%m-%d")

    if start_dt > end_dt:
        raise ValueError("start_date must be on or before end_date")

    ticker = _normalize_symbol(symbol)
    end_dt_exclusive = end_dt + timedelta(days=1)

    df = _download_history(ticker, interval, start_dt, end_dt_exclusive)

    # For NSE symbols entered as RELIANCE style, try .NS fallback.
    if df.empty and "." not in ticker:
        df = _download_history(
            f"{ticker}.NS", interval, start_dt, end_dt_exclusive
        )

    if df.empty:
        raise ValueError(
            "No historical data found for the given symbol/range/interval. "
            "Try an older date range or use exchange-qualified symbols like RELIANCE.NS."
        )

    df = _flatten_columns(df).reset_index()

    required = {"open", "high", "low", "close", "volume"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Historical data missing columns: {sorted(missing)}")

    candles = []
    for _, row in df.iterrows():
        candles.append(
            {
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
                "volume": float(row["volume"]),
            }
        )

    return candles


def _calculate_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, pd.NA)
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(50)


def _calculate_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["high"]
    low = df["low"]
    close = df["close"]
    tr = pd.concat(
        [
            high - low,
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.rolling(period).mean()


def _calculate_adx(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high = df["high"]
    low = df["low"]
    close = df["close"]

    up_move = high.diff()
    down_move = -low.diff()

    plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)

    tr = pd.concat(
        [
            high - low,
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs(),
        ],
        axis=1,
    ).max(axis=1)

    atr = tr.rolling(period).mean().replace(0, pd.NA)
    plus_di = 100 * (plus_dm.rolling(period).mean() / atr)
    minus_di = 100 * (minus_dm.rolling(period).mean() / atr)

    dx = ((plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, pd.NA)) * 100
    adx = dx.rolling(period).mean()
    return adx.fillna(0)


def prepare_strategy_data(candles):
    df = pd.DataFrame(candles).copy()

    if df.empty:
        return []

    for column in ["open", "high", "low", "close", "volume"]:
        if column not in df.columns:
            raise ValueError(f"Missing candle field: {column}")
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df = df.dropna(subset=["open", "high", "low", "close", "volume"]).reset_index(
        drop=True
    )
    if len(df) < 60:
        raise ValueError("Not enough candles to prepare strategy data (need at least 60)")

    df["ema20"] = df["close"].ewm(span=20, adjust=False).mean()
    df["ema50"] = df["close"].ewm(span=50, adjust=False).mean()
    df["rsi"] = _calculate_rsi(df["close"], period=14)
    df["atr"] = _calculate_atr(df, period=14)
    df["adx"] = _calculate_adx(df, period=14)
    df["typical_price"] = (df["high"] + df["low"] + df["close"]) / 3
    df["vwap"] = (
        (df["typical_price"] * df["volume"]).cumsum()
        / df["volume"].replace(0, pd.NA).cumsum()
    ).fillna(df["close"])

    enriched = []
    for i in range(50, len(df) - 1):
        prev_close = df["close"].iloc[i - 1]
        current = df.iloc[i]
        next_candle = df.iloc[i + 1]

        lookback_20 = df.iloc[max(0, i - 20) : i]
        swing_window = df.iloc[max(0, i - 10) : i]

        avg_volume = float(lookback_20["volume"].mean()) if not lookback_20.empty else 0.0
        avg_candle_range = (
            float((lookback_20["high"] - lookback_20["low"]).mean())
            if not lookback_20.empty
            else 0.0
        )
        resistance = float(lookback_20["high"].max()) if not lookback_20.empty else float(
            current["high"]
        )
        support = float(lookback_20["low"].min()) if not lookback_20.empty else float(
            current["low"]
        )
        swing_low = float(swing_window["low"].min()) if not swing_window.empty else float(
            current["low"]
        )
        swing_high = (
            float(swing_window["high"].max())
            if not swing_window.empty
            else float(current["high"])
        )

        close = float(current["close"])
        high = float(current["high"])
        low = float(current["low"])
        candle_range = max(high - low, 0.0)
        candle_body = abs(close - float(current["open"]))
        day_change = (
            ((close - float(prev_close)) / float(prev_close)) * 100 if prev_close else 0.0
        )

        enriched.append(
            {
                "adx": float(current["adx"]) if pd.notna(current["adx"]) else 0.0,
                "candle_range": float(candle_range),
                "avg_candle_range": float(avg_candle_range),
                "volume": float(current["volume"]),
                "avg_volume": float(avg_volume) if avg_volume > 0 else 1.0,
                "day_change": float(day_change),
                "atr": float(current["atr"]) if pd.notna(current["atr"]) else 0.0,
                "ema20": float(current["ema20"]),
                "ema50": float(current["ema50"]),
                "price": close,
                "vwap": float(current["vwap"]),
                "close": close,
                "resistance": float(resistance),
                "support": float(support),
                "rsi": float(current["rsi"]) if pd.notna(current["rsi"]) else 50.0,
                "candle_body": float(candle_body),
                "swing_low": float(swing_low),
                "swing_high": float(swing_high),
                "next_high": float(next_candle["high"]),
                "next_low": float(next_candle["low"]),
            }
        )

    return enriched


def prepare_live_strategy_data(candles, live_price):
    df = pd.DataFrame(candles).copy()

    if df.empty:
        raise ValueError("No candles provided for live strategy")

    for column in ["open", "high", "low", "close", "volume"]:
        if column not in df.columns:
            raise ValueError(f"Missing candle field: {column}")
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df = df.dropna(subset=["open", "high", "low", "close", "volume"]).reset_index(
        drop=True
    )
    if len(df) < 60:
        raise ValueError("Not enough candles for live strategy (need at least 60)")

    ltp = float(live_price)
    last_idx = df.index[-1]

    # Keep last candle aligned with current market price.
    df.at[last_idx, "close"] = ltp
    df.at[last_idx, "high"] = max(float(df.at[last_idx, "high"]), ltp)
    df.at[last_idx, "low"] = min(float(df.at[last_idx, "low"]), ltp)

    df["ema20"] = df["close"].ewm(span=20, adjust=False).mean()
    df["ema50"] = df["close"].ewm(span=50, adjust=False).mean()
    df["rsi"] = _calculate_rsi(df["close"], period=14)
    df["atr"] = _calculate_atr(df, period=14)
    df["adx"] = _calculate_adx(df, period=14)
    df["typical_price"] = (df["high"] + df["low"] + df["close"]) / 3
    df["vwap"] = (
        (df["typical_price"] * df["volume"]).cumsum()
        / df["volume"].replace(0, pd.NA).cumsum()
    ).fillna(df["close"])

    i = len(df) - 1
    current = df.iloc[i]
    prev_close = df["close"].iloc[i - 1]

    lookback_20 = df.iloc[max(0, i - 20) : i]
    swing_window = df.iloc[max(0, i - 10) : i]

    avg_volume = float(lookback_20["volume"].mean()) if not lookback_20.empty else 0.0
    avg_candle_range = (
        float((lookback_20["high"] - lookback_20["low"]).mean())
        if not lookback_20.empty
        else 0.0
    )
    resistance = float(lookback_20["high"].max()) if not lookback_20.empty else float(
        current["high"]
    )
    support = float(lookback_20["low"].min()) if not lookback_20.empty else float(
        current["low"]
    )
    swing_low = float(swing_window["low"].min()) if not swing_window.empty else float(
        current["low"]
    )
    swing_high = float(swing_window["high"].max()) if not swing_window.empty else float(
        current["high"]
    )

    close = float(current["close"])
    high = float(current["high"])
    low = float(current["low"])
    candle_range = max(high - low, 0.0)
    candle_body = abs(close - float(current["open"]))
    day_change = ((close - float(prev_close)) / float(prev_close) * 100) if prev_close else 0.0

    return {
        "adx": float(current["adx"]) if pd.notna(current["adx"]) else 0.0,
        "candle_range": float(candle_range),
        "avg_candle_range": float(avg_candle_range),
        "volume": float(current["volume"]),
        "avg_volume": float(avg_volume) if avg_volume > 0 else 1.0,
        "day_change": float(day_change),
        "atr": float(current["atr"]) if pd.notna(current["atr"]) else 0.0,
        "ema20": float(current["ema20"]),
        "ema50": float(current["ema50"]),
        "price": close,
        "vwap": float(current["vwap"]),
        "close": close,
        "resistance": float(resistance),
        "support": float(support),
        "rsi": float(current["rsi"]) if pd.notna(current["rsi"]) else 50.0,
        "candle_body": float(candle_body),
        "swing_low": float(swing_low),
        "swing_high": float(swing_high),
    }
