"""Simple historical backtester for the intraday breakout scanner.

This module is intentionally self-contained so it can be used to
validate the scanner logic on historical OHLCV data without touching
the live `/scan-market` endpoint.
"""

from __future__ import annotations

from typing import Dict, List

import statistics

import yfinance as yf


def _normalize_timeframe(timeframe: str) -> str:
    """Map internal timeframe strings to yfinance intervals.

    Accepts values like "5m", "5minute", etc. Defaults to 5m.
    """

    value = (timeframe or "").strip().lower()
    mapping = {
        "1m": "1m",
        "1minute": "1m",
        "3m": "5m",
        "3minute": "5m",
        "5m": "5m",
        "5minute": "5m",
        "10m": "15m",
        "10minute": "15m",
        "15m": "15m",
        "15minute": "15m",
        "30m": "30m",
        "30minute": "30m",
        "60m": "60m",
        "60minute": "60m",
        "1h": "60m",
        "day": "1d",
        "1d": "1d",
    }
    return mapping.get(value, "5m")


def _load_ohlcv(symbol: str, timeframe: str, lookback_days: int):
    """Load historical OHLCV candles for a symbol using yfinance.

    Uses intraday intervals (e.g. 5m) with a configurable lookback window.
    """

    interval = _normalize_timeframe(timeframe)
    period_days = max(1, int(lookback_days or 1))
    period = f"{period_days}d"

    df = yf.download(
        symbol,
        period=period,
        interval=interval,
        auto_adjust=True,
        progress=False,
    )

    if df.empty:
        return None

    # Normalise columns to a simple lower-case OHLCV schema
    cols = {str(col).lower(): col for col in df.columns}
    required = ["open", "high", "low", "close", "volume"]
    if not all(name in cols for name in required):
        return None

    open_col = cols["open"]
    high_col = cols["high"]
    low_col = cols["low"]
    close_col = cols["close"]
    volume_col = cols["volume"]

    candles = []
    for _, row in df.iterrows():
        try:
            candles.append(
                {
                    "open": float(row[open_col]),
                    "high": float(row[high_col]),
                    "low": float(row[low_col]),
                    "close": float(row[close_col]),
                    "volume": float(row[volume_col]),
                }
            )
        except (TypeError, ValueError):
            continue

    return candles


def _run_scanner_on_candles(candles: List[Dict]) -> Dict[str, float]:
    """Apply a simple breakout + volume strategy and compute stats.

    Rules (per trade):
    - Breakout level = max of last 15 highs
    - Entry when close > breakout_level (price closes above recent range)
    - Volume spike: current volume > 1.2x average of last 30 volumes
    - Trade parameters:
        entry      = breakout_level
        stop_loss  = entry * 0.99  ( -1%)
        target     = entry * 1.02  (+2%)

    A trade is considered closed when either stop or target is hit on
    any subsequent candle (first touch wins). Returns are measured in
    percent from entry price.
    """

    if not candles or len(candles) < 60:
        return {
            "total_trades": 0,
            "wins": 0,
            "losses": 0,
            "win_rate": 0.0,
            "avg_return": 0.0,
        }

    closes = [c["close"] for c in candles]
    highs = [c["high"] for c in candles]
    lows = [c["low"] for c in candles]
    volumes = [c["volume"] for c in candles]

    total_trades = 0
    wins = 0
    losses = 0
    trade_returns: List[float] = []

    for i in range(45, len(candles) - 1):
        current_close = closes[i]
        current_volume = volumes[i]

        # Need at least 30 candles for volume average and 15 for breakout window
        vol_start = max(0, i - 30)
        vol_window = volumes[vol_start:i]
        if len(vol_window) < 30:
            continue

        avg_volume = statistics.fmean(vol_window)
        if avg_volume <= 0:
            continue

        volume_ratio = current_volume / avg_volume
        if volume_ratio <= 1.2:
            continue

        window_start = max(0, i - 15)
        recent_highs = highs[window_start:i]
        if not recent_highs:
            continue

        breakout_level = max(recent_highs)
        if breakout_level <= 0:
            continue

        # Require close above breakout level (simple breakout condition)
        if current_close <= breakout_level:
            continue

        entry = breakout_level
        stop_loss = entry * 0.99
        target = entry * 1.02

        outcome = None
        pnl_pct = 0.0

        # Look ahead to see if target or stop is hit first
        for j in range(i + 1, len(candles)):
            bar_high = highs[j]
            bar_low = lows[j]

            # Conservative ordering: stop first, then target
            if bar_low <= stop_loss:
                outcome = "LOSS"
                pnl_pct = -1.0
                break
            if bar_high >= target:
                outcome = "WIN"
                pnl_pct = 2.0
                break

        if outcome is None:
            # Trade never reached stop or target within lookback window
            continue

        total_trades += 1
        if outcome == "WIN":
            wins += 1
        else:
            losses += 1

        trade_returns.append(pnl_pct)

    if total_trades == 0:
        return {
            "total_trades": 0,
            "wins": 0,
            "losses": 0,
            "win_rate": 0.0,
            "avg_return": 0.0,
        }

    win_rate = (wins / total_trades) * 100.0
    avg_return = statistics.fmean(trade_returns) if trade_returns else 0.0

    return {
        "total_trades": int(total_trades),
        "wins": int(wins),
        "losses": int(losses),
        "win_rate": round(win_rate, 2),
        "avg_return": round(avg_return, 2),
    }


def run_backtest(symbol: str, timeframe: str = "5m", lookback_days: int = 60) -> Dict[str, float]:
    """Run the breakout + volume backtest for a single symbol.

    This is the main entrypoint used by the FastAPI `/backtest` endpoint.
    """

    candles = _load_ohlcv(symbol, timeframe, lookback_days)
    if not candles:
        return {
            "total_trades": 0,
            "wins": 0,
            "losses": 0,
            "win_rate": 0.0,
            "avg_return": 0.0,
        }

    return _run_scanner_on_candles(candles)

