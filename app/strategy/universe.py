from __future__ import annotations

import time

import pandas as pd


NSE_EQUITY_LIST_URL = "https://archives.nseindia.com/content/equities/EQUITY_L.csv"

DEFAULT_UNIVERSE = [
    "TCS",
    "RELIANCE",
    "INFY",
    "HDFCBANK",
    "ICICIBANK",
    "LT",
    "SBIN",
    "AXISBANK",
    "ITC",
    "BHARTIARTL",
    "MARUTI",
    "ASIANPAINT",
]

_UNIVERSE_CACHE: list[str] = []
_UNIVERSE_CACHE_TS: float = 0.0
_CACHE_TTL_SECONDS = 60 * 60 * 6


def _clean_symbols(values) -> list[str]:
    cleaned = []
    seen = set()
    for raw in values:
        symbol = str(raw or "").strip().upper()
        if not symbol or symbol in seen:
            continue
        if "|" in symbol or "." in symbol:
            continue
        cleaned.append(symbol)
        seen.add(symbol)
    return cleaned


def load_stock_universe(max_symbols: int = 500) -> list[str]:
    global _UNIVERSE_CACHE, _UNIVERSE_CACHE_TS

    now = time.time()
    if _UNIVERSE_CACHE and (now - _UNIVERSE_CACHE_TS) < _CACHE_TTL_SECONDS:
        if max_symbols > 0:
            return _UNIVERSE_CACHE[:max_symbols]
        return list(_UNIVERSE_CACHE)

    symbols = []
    try:
        df = pd.read_csv(NSE_EQUITY_LIST_URL)
        if "SYMBOL" in df.columns:
            symbols = _clean_symbols(df["SYMBOL"].tolist())
    except Exception:
        symbols = []

    if not symbols:
        symbols = list(DEFAULT_UNIVERSE)

    _UNIVERSE_CACHE = symbols
    _UNIVERSE_CACHE_TS = now

    if max_symbols > 0:
        return symbols[:max_symbols]
    return symbols
