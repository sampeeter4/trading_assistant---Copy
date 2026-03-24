from __future__ import annotations

from datetime import date, datetime, timedelta
from urllib.parse import quote

import requests


UPSTOX_BASE_URL = "https://api.upstox.com/v2/historical-candle"

# Quick symbol -> instrument mapping. Add more keys as needed.
SYMBOL_MAP = {
    "RELIANCE": "NSE_EQ|INE002A01018",
    "INFY": "NSE_EQ|INE009A01021",
    "TCS": "NSE_EQ|INE467B01029",
    "HDFCBANK": "NSE_EQ|INE040A01034",
    "ICICIBANK": "NSE_EQ|INE090A01021",
    "SBIN": "NSE_EQ|INE062A01020",
    "AXISBANK": "NSE_EQ|INE238A01034",
}

INTERVAL_CHUNK_DAYS = {
    "1minute": 7,
    "3minute": 30,
    "5minute": 30,
    "10minute": 30,
    "15minute": 30,
    "30minute": 30,
    "60minute": 30,
}


def resolve_instrument_key(symbol_or_key: str) -> str | None:
    value = symbol_or_key.strip().upper()
    if not value:
        return None
    if "|" in value:
        return value
    return SYMBOL_MAP.get(value)


def _fetch_historical_data_range(
    instrument_key: str,
    interval: str,
    start_date: str,
    end_date: str,
    access_token: str,
):
    encoded_key = quote(instrument_key, safe="")
    url = f"{UPSTOX_BASE_URL}/{encoded_key}/{interval}/{end_date}/{start_date}"

    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {access_token}",
    }

    response = requests.get(url, headers=headers, timeout=30)
    payload = response.json() if response.content else {}

    if response.status_code != 200:
        error_message = payload.get("errors") or payload.get("message") or payload
        raise ValueError(
            "Upstox historical API error "
            f"(interval={interval}, start={start_date}, end={end_date}): {error_message}"
        )

    candles_raw = payload.get("data", {}).get("candles")
    if not isinstance(candles_raw, list):
        raise ValueError("Invalid response from Upstox historical candle API")

    candles = []
    for candle in candles_raw:
        if not isinstance(candle, list) or len(candle) < 6:
            continue
        candles.append(
            {
                "timestamp": candle[0],
                "open": float(candle[1]),
                "high": float(candle[2]),
                "low": float(candle[3]),
                "close": float(candle[4]),
                "volume": float(candle[5]),
            }
        )

    return candles


def fetch_historical_data(
    instrument_key: str,
    interval: str,
    start_date: str,
    end_date: str,
    access_token: str,
):
    try:
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError("Dates must be in YYYY-MM-DD format") from exc

    if start_dt > end_dt:
        raise ValueError("start_date must be before or equal to end_date")

    chunk_days = INTERVAL_CHUNK_DAYS.get(interval)
    all_candles = []

    if chunk_days:
        chunk_start = start_dt
        while chunk_start <= end_dt:
            chunk_end = min(chunk_start + timedelta(days=chunk_days - 1), end_dt)
            chunk_candles = _fetch_historical_data_range(
                instrument_key=instrument_key,
                interval=interval,
                start_date=chunk_start.strftime("%Y-%m-%d"),
                end_date=chunk_end.strftime("%Y-%m-%d"),
                access_token=access_token,
            )
            all_candles.extend(chunk_candles)
            chunk_start = chunk_end + timedelta(days=1)
    else:
        all_candles = _fetch_historical_data_range(
            instrument_key=instrument_key,
            interval=interval,
            start_date=start_date,
            end_date=end_date,
            access_token=access_token,
        )

    if not all_candles:
        raise ValueError("No candles returned by Upstox for given inputs")

    # Deduplicate by timestamp and keep oldest -> newest.
    deduped = {row["timestamp"]: row for row in all_candles}
    candles = sorted(deduped.values(), key=lambda row: row["timestamp"])
    return candles


def fetch_recent_candles(
    instrument_key: str,
    interval: str,
    access_token: str,
    lookback_days: int = 10,
    max_candles: int = 300,
):
    end_date = date.today()
    start_date = end_date - timedelta(days=lookback_days)

    candles = fetch_historical_data(
        instrument_key=instrument_key,
        interval=interval,
        start_date=start_date.strftime("%Y-%m-%d"),
        end_date=end_date.strftime("%Y-%m-%d"),
        access_token=access_token,
    )
    return candles[-max_candles:] if max_candles > 0 else candles


def get_live_price(instrument_key: str, access_token: str) -> float:
    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {access_token}",
    }
    response = requests.get(
        "https://api.upstox.com/v2/market-quote/ltp",
        params={"instrument_key": instrument_key},
        headers=headers,
        timeout=30,
    )
    payload = response.json() if response.content else {}

    if response.status_code != 200:
        error_message = payload.get("errors") or payload.get("message") or payload
        raise ValueError(f"Upstox LTP API error: {error_message}")

    data = payload.get("data")
    if not isinstance(data, dict) or not data:
        raise ValueError("Invalid response from Upstox LTP API")

    quote_data = data.get(instrument_key)
    if quote_data is None:
        # Fallback for key format variations returned by broker
        quote_data = next(iter(data.values()))

    last_price = (
        quote_data.get("last_price")
        or quote_data.get("ltp")
        or quote_data.get("close")
    )
    if last_price is None:
        raise ValueError("LTP value missing in Upstox response")

    return float(last_price)
