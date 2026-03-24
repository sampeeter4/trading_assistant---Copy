import asyncio

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi_cache import FastAPICache
from fastapi_cache.backends.inmemory import InMemoryBackend
from fastapi_cache.decorator import cache
from pydantic import BaseModel
from dotenv import load_dotenv
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from database import Base, SessionLocal, engine
from models import Trade, ScannerSignal
from schemas import AnalyzeResponse, TradesResponse, ScannerSignalsResponse
from logger import log_info, log_error
from backtest import run_backtest
from paper_engine import PaperAccount, open_trade, update_trades
from risk_gate import RiskGate, KillSwitch
from app.strategy.backtest import run_backtest as run_strategy_backtest
from app.strategy.data import prepare_live_strategy_data, prepare_strategy_data
from app.strategy.upstox_data import (
    SYMBOL_MAP,
    fetch_recent_candles,
    fetch_historical_data as fetch_upstox_historical_data,
    get_live_price,
    resolve_instrument_key,
)
from app.strategy.engine import (
    calculate_breakout_triggers,
    generate_signal,
    summarize_strategy_points,
)
from app.strategy.universe import load_stock_universe
import requests
import yfinance as yf
import os
from datetime import datetime, time
from zoneinfo import ZoneInfo
import pandas as pd
import time as time_module


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOTENV_PATH = os.path.join(BASE_DIR, ".env")
load_dotenv(dotenv_path=DOTENV_PATH, override=True)


def get_upstox_credentials():
    # Re-load .env each call so runtime token updates are picked up.
    load_dotenv(dotenv_path=DOTENV_PATH, override=True)
    return (
        os.getenv("UPSTOX_API_KEY"),
        os.getenv("UPSTOX_API_SECRET"),
        os.getenv("UPSTOX_ACCESS_TOKEN"),
    )


UPSTOX_API_KEY, UPSTOX_API_SECRET, UPSTOX_ACCESS_TOKEN = get_upstox_credentials()
IST = ZoneInfo("Asia/Kolkata")
MARKET_OPEN_TIME = time(9, 15)
MARKET_CLOSE_TIME = time(15, 30)


def _load_nse_holidays() -> set:
    raw_holidays = os.getenv("NSE_HOLIDAYS", "")
    holidays = set()
    for raw in raw_holidays.split(","):
        value = raw.strip()
        if not value:
            continue
        try:
            holidays.add(datetime.strptime(value, "%Y-%m-%d").date())
        except ValueError:
            continue
    return holidays


def _market_session_status(now: datetime | None = None) -> tuple[str, str]:
    current = now or datetime.now(IST)
    current_date = current.date()
    current_time = current.time()

    if current.weekday() >= 5:
        return "CLOSED", "Market closed (Weekend)"

    if current_date in _load_nse_holidays():
        return "CLOSED", "Market closed (Holiday)"

    if current_time < MARKET_OPEN_TIME or current_time > MARKET_CLOSE_TIME:
        return "CLOSED", "Market closed (Trading hours: 09:15-15:30 IST)"

    return "OPEN", "Market open"


def _compute_confidence(score: float) -> str:
    """Map numeric score into a simple confidence band.

    HIGH (>= 8), MEDIUM (6-7), LOW (< 6).
    """

    try:
        value = float(score)
    except (TypeError, ValueError):
        return "LOW"

    if value >= 8:
        return "HIGH"
    if value >= 6:
        return "MEDIUM"
    return "LOW"


def _build_signal_explanation(
    *,
    symbol: str,
    direction: str,
    score: float,
    volume_ratio: float,
    rsi: float,
    market_trend: str | None,
) -> str:
    """Generate a human-readable explanation for a scanner signal.

    This is intentionally simple and rule-based so that users can
    understand *why* a setup was selected.
    """

    reasons: list[str] = []

    if volume_ratio > 1.5:
        reasons.append(f"Volume spike ({volume_ratio:.1f}x average)")

    if rsi > 55 and rsi < 80:
        reasons.append(f"RSI bullish momentum ({rsi:.0f})")
    elif rsi < 45:
        reasons.append(f"RSI bearish pressure ({rsi:.0f})")

    if market_trend == "bullish":
        reasons.append("Nifty market trend is bullish")
    elif market_trend == "bearish":
        reasons.append("Nifty market trend is bearish")

    if direction == "BUY":
        heading = f"Bullish breakout setup detected in {symbol}"
    else:
        heading = f"Bearish breakdown setup detected in {symbol}"

    if not reasons:
        return heading

    bullet_lines = "\n".join(f"• {text}" for text in reasons)
    return f"{heading}\n{bullet_lines}"


def _get_market_trend(interval: str = "5minute") -> str | None:
    """Approximate overall market trend using Nifty.

    Uses Nifty 50 index via yfinance ("^NSEI") and a 20-period EMA on
    recent closes. Returns "bullish", "bearish", or None if unavailable.
    """
    try:
        # Map Upstox-style interval to yfinance interval via helper
        yf_interval = _upstox_to_yf_interval(interval)
    except Exception:
        yf_interval = "5m"

    try:
        ticker = yf.Ticker("^NSEI")
        hist = ticker.history(period="10d", interval=yf_interval)
        if hist.empty or len(hist) < 25:
            return None

        # Normalise column names to lower-case for safety
        hist = hist.rename(columns=str.lower)
        if "close" not in hist.columns:
            return None

        close = hist["close"]
        ema20 = close.ewm(span=20).mean().iloc[-1]
        current = float(close.iloc[-1])

        if current > ema20:
            return "bullish"
        if current < ema20:
            return "bearish"
        return None
    except Exception:
        return None


# Hard cap for how long /scan-market should spend per request (in seconds).
SCAN_MARKET_MAX_DURATION = 10.0




limiter = Limiter(key_func=get_remote_address)

app = FastAPI()
app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)


class StockRequest(BaseModel):
    symbol: str


class StrategyBacktestRequest(BaseModel):
    historical_data: list[dict]
    capital: float = 100000
    risk_percent: float = 0.01


class AutoBacktestRequest(BaseModel):
    symbol: str
    interval: str = "5minute"
    start_date: str
    end_date: str
    capital: float = 100000
    risk_percent: float = 0.01


# Global paper trading and risk control state
account = PaperAccount(capital=100000)
risk_gate = RiskGate()
kill_switch = KillSwitch(max_drawdown=0.1)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5175",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5175",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():

    return {"message": "Trading Assistant API Running"}


@app.post("/check-stock")
async def check_stock(request: StockRequest):
    dummy_data = {
        "adx": 30,
        "candle_range": 5,
        "avg_candle_range": 2,
        "volume": 500000,
        "avg_volume": 200000,
        "day_change": 2.5,
        "atr": 3,
        "ema20": 102,
        "ema50": 98,
        "price": 105,
        "vwap": 101,
        "close": 110,
        "resistance": 108,
        "support": 95,
        "rsi": 60,
        "candle_body": 4,
        "swing_low": 100,
        "swing_high": 115,
    }
    return generate_signal(dummy_data)


@app.get("/analyze-live")
async def analyze_live(symbol: str):
    try:
        market_status, market_message = _market_session_status()
        is_market_closed = market_status == "CLOSED"

        _, _, access_token = get_upstox_credentials()
        instrument_key = resolve_instrument_key(symbol)
        candles = []
        ltp = None

        # Primary source: Upstox when instrument key mapping and token are available.
        if instrument_key and access_token:
            try:
                candles = fetch_recent_candles(
                    instrument_key=instrument_key,
                    interval="1minute",
                    access_token=access_token,
                    lookback_days=10,
                    max_candles=300,
                )
                if candles:
                    if is_market_closed:
                        ltp = float(candles[-1]["close"])
                    else:
                        try:
                            ltp = get_live_price(instrument_key, access_token)
                        except Exception:
                            ltp = float(candles[-1]["close"])
            except Exception:
                candles = []
                ltp = None

        # Fallback for symbols not mapped in Upstox map or when Upstox fetch fails.
        if not candles:
            candles = _fetch_recent_candles_for_symbol(symbol, max_candles=300)
            if not candles:
                return {
                    "signal": "NO_TRADE",
                    "message": (
                        "No candle data available for this symbol. "
                        "Try another symbol or add Upstox instrument mapping."
                    ),
                }

            ltp = float(candles[-1]["close"])
            if not is_market_closed:
                try:
                    ltp = _get_live_price_for_symbol(symbol.upper())
                except Exception:
                    pass

        strategy_data = prepare_live_strategy_data(candles, ltp)
        result = generate_signal(strategy_data)

        final_signal = result.get("signal")
        if final_signal == "BUY":
            response = {
                "signal": "BUY",
                "entry": result.get("entry"),
                "stop_loss": result.get("stop_loss"),
                "target1": result.get("target1"),
                "target2": result.get("target2"),
                "risk_reward": result.get("risk_reward"),
            }
            if is_market_closed:
                response["message"] = (
                    f"{market_message}. Setup generated for next trading session."
                )
            return response

        if final_signal == "SELL":
            response = {
                "signal": "SELL",
                "entry": result.get("entry"),
                "stop_loss": result.get("stop_loss"),
                "target1": result.get("target1"),
                "target2": result.get("target2"),
                "risk_reward": result.get("risk_reward"),
            }
            if is_market_closed:
                response["message"] = (
                    f"{market_message}. Setup generated for next trading session."
                )
            return response

        strategy_summary = summarize_strategy_points(strategy_data)
        trigger_payload = {}
        if result.get("buy_trigger") is not None:
            trigger_payload["buy_trigger"] = result.get("buy_trigger")
        if result.get("sell_trigger") is not None:
            trigger_payload["sell_trigger"] = result.get("sell_trigger")

        if is_market_closed:
            response = {
                "signal": "NO_TRADE",
                "message": (
                    f"{market_message}. No valid setup for next trading session."
                ),
                "strategies_used": strategy_summary["strategies_used"],
                "strategy_points": strategy_summary["strategy_points"],
            }
            response.update(trigger_payload)
            return response

        response = {
            "signal": "NO_TRADE",
            "message": "No valid setup according to strategy conditions.",
            "strategies_used": strategy_summary["strategies_used"],
            "strategy_points": strategy_summary["strategy_points"],
        }
        response.update(trigger_payload)
        return response
    except Exception:
        return {"signal": "NO_TRADE", "message": "Live analysis unavailable"}


def decision_from_probability(probability: float) -> str:
    return "NO STRATEGY ACTIVE"


def _token_preview(token: str | None) -> str:
    if not token:
        return "None"
    return f"{token[:10]}..."


@app.on_event("startup")
async def startup() -> None:
    _, _, token = get_upstox_credentials()
    FastAPICache.init(InMemoryBackend())
    Base.metadata.create_all(bind=engine)
    print(f"TOKEN LOADED: {_token_preview(token)}")


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    log_error(f"Unhandled error: {exc}")
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "details": str(exc)},
    )


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(status_code=429, content={"error": "Rate limit exceeded"})


@app.get("/analyze/{symbol}")
async def analyze_symbol(symbol: str, capital: float = 100000):

    try:
        live = _get_live_price_for_symbol(symbol.upper())
        return {
            "symbol": symbol.upper(),
            "live_price": live,
            "status": "LIVE_MONITORING",
        }
    except Exception as e:
        return {"error": str(e), "symbol": symbol}


def _get_live_price_for_symbol(symbol: str) -> float:
    ticker = yf.Ticker(symbol + ".NS")
    data = ticker.history(period="1d", interval="1m")

    if data.empty:
        raise ValueError("No data found")

    return round(float(data["Close"].iloc[-1]), 2)


def _fetch_recent_candles_for_symbol(
    symbol: str, max_candles: int = 300, interval: str = "1m"
) -> list[dict]:
    normalized = symbol.strip().upper()
    if not normalized or "|" in normalized:
        return []

    yf_symbol = normalized if "." in normalized else f"{normalized}.NS"
    df = yf.download(
        yf_symbol,
        period="7d",
        interval=interval,
        auto_adjust=True,
        progress=False,
    )

    if df.empty:
        return []

    if hasattr(df.columns, "nlevels") and df.columns.nlevels > 1:
        df.columns = [str(col[0]).lower() for col in df.columns]
    else:
        df.columns = [str(col).lower() for col in df.columns]

    required_columns = {"open", "high", "low", "close", "volume"}
    if not required_columns.issubset(df.columns):
        return []

    sliced = df.tail(max_candles) if max_candles > 0 else df
    candles = []
    for index, row in sliced.iterrows():
        try:
            timestamp = None
            if hasattr(index, "to_pydatetime"):
                timestamp = int(index.to_pydatetime().timestamp())
            elif hasattr(index, "timestamp"):
                timestamp = int(index.timestamp())

            candles.append(
                {
                    "timestamp": timestamp,
                    "open": float(row["open"]),
                    "high": float(row["high"]),
                    "low": float(row["low"]),
                    "close": float(row["close"]),
                    "volume": float(row["volume"]),
                }
            )
        except (TypeError, ValueError):
            continue

    return candles


def _normalize_live_interval(interval: str) -> str:
    value = (interval or "").strip().lower()
    mapping = {
        "1m": "1minute",
        "1minute": "1minute",
        "3m": "3minute",
        "3minute": "3minute",
        "5m": "5minute",
        "5minute": "5minute",
        "10m": "10minute",
        "10minute": "10minute",
        "15m": "15minute",
        "15minute": "15minute",
        "30m": "30minute",
        "30minute": "30minute",
        "60m": "60minute",
        "60minute": "60minute",
        "1h": "60minute",
    }
    return mapping.get(value, "5minute")


def _upstox_to_yf_interval(interval: str) -> str:
    mapping = {
        "1minute": "1m",
        "3minute": "5m",
        "5minute": "5m",
        "10minute": "15m",
        "15minute": "15m",
        "30minute": "30m",
        "60minute": "60m",
    }
    return mapping.get(interval, "5m")


def _safe_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_chart_timestamp(value):
    if value is None:
        return None

    if isinstance(value, (int, float)):
        return int(value)

    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return None
        try:
            return int(float(raw))
        except ValueError:
            pass
        try:
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return None
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=IST)
        return int(parsed.timestamp())

    return None


def _format_chart_candles(candles: list[dict], live_price: float | None) -> list[dict]:
    normalized = []
    previous_time = None
    fallback_start = int(datetime.now(IST).timestamp()) - max(len(candles), 1) * 60

    for index, candle in enumerate(candles):
        open_price = _safe_float(candle.get("open"))
        high_price = _safe_float(candle.get("high"))
        low_price = _safe_float(candle.get("low"))
        close_price = _safe_float(candle.get("close"))
        volume = _safe_float(candle.get("volume")) or 0.0

        if None in {open_price, high_price, low_price, close_price}:
            continue

        timestamp = _parse_chart_timestamp(candle.get("timestamp"))
        if timestamp is None:
            if previous_time is None:
                timestamp = fallback_start + (index * 60)
            else:
                timestamp = previous_time + 60
        elif previous_time is not None and timestamp <= previous_time:
            timestamp = previous_time + 60

        previous_time = timestamp
        normalized.append(
            {
                "time": int(timestamp),
                "open": float(open_price),
                "high": float(high_price),
                "low": float(low_price),
                "close": float(close_price),
                "volume": float(volume),
            }
        )

    if normalized and live_price is not None:
        latest = normalized[-1]
        latest_price = float(live_price)
        latest["close"] = latest_price
        latest["high"] = max(latest["high"], latest_price)
        latest["low"] = min(latest["low"], latest_price)

    return normalized


def _build_indicator_series(chart_candles: list[dict]) -> dict[str, list[dict]]:
    ema20 = []
    ema50 = []
    vwap = []

    if not chart_candles:
        return {"ema20": ema20, "ema50": ema50, "vwap": vwap}

    ema20_value = None
    ema50_value = None
    ema20_alpha = 2 / (20 + 1)
    ema50_alpha = 2 / (50 + 1)
    cumulative_price_volume = 0.0
    cumulative_volume = 0.0

    for candle in chart_candles:
        close_price = float(candle["close"])
        high_price = float(candle["high"])
        low_price = float(candle["low"])
        volume = float(candle.get("volume", 0.0))
        time_value = int(candle["time"])

        if ema20_value is None:
            ema20_value = close_price
        else:
            ema20_value = (close_price - ema20_value) * ema20_alpha + ema20_value

        if ema50_value is None:
            ema50_value = close_price
        else:
            ema50_value = (close_price - ema50_value) * ema50_alpha + ema50_value

        typical_price = (high_price + low_price + close_price) / 3
        cumulative_price_volume += typical_price * volume
        cumulative_volume += volume
        vwap_value = (
            cumulative_price_volume / cumulative_volume
            if cumulative_volume > 0
            else close_price
        )

        ema20.append({"time": time_value, "value": round(ema20_value, 2)})
        ema50.append({"time": time_value, "value": round(ema50_value, 2)})
        vwap.append({"time": time_value, "value": round(vwap_value, 2)})

    return {"ema20": ema20, "ema50": ema50, "vwap": vwap}


def _average_candle_range(candles: list[dict]) -> float:
    if not candles:
        return 0.0
    ranges = [max(float(c["high"]) - float(c["low"]), 0.0) for c in candles]
    return sum(ranges) / len(ranges)


def _detect_consolidation_boxes(
    chart_candles: list[dict], window: int = 20, lookback: int = 160
) -> list[dict]:
    if len(chart_candles) < window:
        return []

    recent = chart_candles[-min(len(chart_candles), lookback):]
    candidates = []
    step = max(1, window // 4)

    for end_idx in range(window, len(recent) + 1, step):
        segment = recent[end_idx - window : end_idx]
        highs = [float(item["high"]) for item in segment]
        lows = [float(item["low"]) for item in segment]
        closes = [float(item["close"]) for item in segment]
        if not highs or not lows or not closes:
            continue

        zone_high = max(highs)
        zone_low = min(lows)
        mid_price = (zone_high + zone_low) / 2
        if mid_price <= 0:
            continue

        range_pct = ((zone_high - zone_low) / mid_price) * 100
        avg_range = _average_candle_range(segment)

        prev_start = max(0, end_idx - (window * 2))
        prev_end = max(prev_start, end_idx - window)
        previous_segment = recent[prev_start:prev_end]
        previous_avg_range = (
            _average_candle_range(previous_segment)
            if previous_segment
            else avg_range
        )
        compression = (
            (avg_range / previous_avg_range) if previous_avg_range > 0 else 1.0
        )

        if range_pct <= 2.8 and compression <= 1.15:
            candidates.append(
                {
                    "type": "consolidation",
                    "label": "Consolidation Box",
                    "start_time": int(segment[0]["time"]),
                    "end_time": int(segment[-1]["time"]),
                    "high": round(zone_high, 2),
                    "low": round(zone_low, 2),
                    "score": round(range_pct * compression, 4),
                }
            )

    if not candidates and len(recent) >= window:
        segment = recent[-window:]
        zone_high = max(float(item["high"]) for item in segment)
        zone_low = min(float(item["low"]) for item in segment)
        mid_price = (zone_high + zone_low) / 2
        if mid_price > 0:
            range_pct = ((zone_high - zone_low) / mid_price) * 100
            if range_pct <= 4.0:
                candidates.append(
                    {
                        "type": "consolidation",
                        "label": "Recent Range",
                        "start_time": int(segment[0]["time"]),
                        "end_time": int(segment[-1]["time"]),
                        "high": round(zone_high, 2),
                        "low": round(zone_low, 2),
                        "score": round(range_pct, 4),
                    }
                )

    selected = []
    for candidate in sorted(
        candidates,
        key=lambda item: (item["end_time"], -item["score"]),
        reverse=True,
    ):
        overlaps = False
        for existing in selected:
            if not (
                candidate["end_time"] < existing["start_time"]
                or candidate["start_time"] > existing["end_time"]
            ):
                overlaps = True
                break
        if overlaps:
            continue

        selected.append(candidate)
        if len(selected) >= 2:
            break

    selected = sorted(selected, key=lambda item: item["start_time"])
    for idx, box in enumerate(selected):
        box["id"] = f"consolidation-{idx}-{box['start_time']}-{box['end_time']}"
        box.pop("score", None)

    return selected


def _build_breakout_zones(
    chart_candles: list[dict], levels: dict, consolidation_boxes: list[dict]
) -> list[dict]:
    if not chart_candles:
        return []

    anchor_start = (
        int(consolidation_boxes[-1]["start_time"])
        if consolidation_boxes
        else int(chart_candles[max(0, len(chart_candles) - 30)]["time"])
    )
    anchor_end = int(chart_candles[-1]["time"])
    last_close = float(chart_candles[-1]["close"])

    box_range = 0.0
    if consolidation_boxes:
        latest = consolidation_boxes[-1]
        box_range = max(float(latest["high"]) - float(latest["low"]), 0.0)

    zone_thickness = max(box_range * 0.15, last_close * 0.0015)
    if zone_thickness <= 0:
        zone_thickness = 0.5
    half_thickness = zone_thickness / 2

    zones = []
    buy_trigger = _safe_float(levels.get("buy_trigger"))
    if buy_trigger is not None:
        zones.append(
            {
                "id": f"breakout-buy-{anchor_start}-{anchor_end}",
                "type": "breakout",
                "direction": "buy",
                "label": "BUY Breakout Zone",
                "start_time": anchor_start,
                "end_time": anchor_end,
                "high": round(buy_trigger + half_thickness, 2),
                "low": round(buy_trigger - half_thickness, 2),
            }
        )

    sell_trigger = _safe_float(levels.get("sell_trigger"))
    if sell_trigger is not None:
        zones.append(
            {
                "id": f"breakout-sell-{anchor_start}-{anchor_end}",
                "type": "breakout",
                "direction": "sell",
                "label": "SELL Breakout Zone",
                "start_time": anchor_start,
                "end_time": anchor_end,
                "high": round(sell_trigger + half_thickness, 2),
                "low": round(sell_trigger - half_thickness, 2),
            }
        )

    return zones


def _scan_market_symbol(
    symbol: str,
    interval: str,
    min_price: float,
    strict: bool = True,
    market_trend: str | None = None,
) -> dict | None:
    """Scan a single symbol using production-ready intraday scanner logic.

    This adapts the user-provided `_scan_market_symbol(symbol, candles, mode)`
    implementation to the existing signature used by `/scan-market`.
    """
    normalized_symbol = symbol.strip().upper()
    if not normalized_symbol:
        return None

    market_status, _ = _market_session_status()
    is_market_closed = market_status == "CLOSED"

    _, _, access_token = get_upstox_credentials()
    instrument_key = resolve_instrument_key(normalized_symbol)
    candles: list[dict] = []
    live_price: float | None = None

    # Fetch recent candles from Upstox first, then fall back to yfinance
    try:
        if instrument_key and access_token:
            candles = fetch_recent_candles(
                instrument_key=instrument_key,
                interval=interval,
                access_token=access_token,
                lookback_days=10,
                max_candles=180,
            )
            if candles:
                live_price = float(candles[-1]["close"])
                if not is_market_closed:
                    try:
                        live_price = get_live_price(instrument_key, access_token)
                    except Exception:
                        pass
    except Exception:
        candles = []
        live_price = None

    if not candles:
        yf_interval = _upstox_to_yf_interval(interval)
        candles = _fetch_recent_candles_for_symbol(
            normalized_symbol, max_candles=180, interval=yf_interval
        )
        if not candles:
            return None

        live_price = float(candles[-1]["close"])
        if not is_market_closed:
            try:
                live_price = _get_live_price_for_symbol(normalized_symbol)
            except Exception:
                pass

    if live_price is None or float(live_price) < float(min_price):
        return None

    # Guard: need enough history to compute EMAs/RSI reliably
    # Use a slightly softer requirement so illiquid but active names are not all dropped.
    if len(candles) < 30:
        return None

    # Align last candle with latest price
    last_close = _safe_float(candles[-1].get("close"))
    if last_close is not None:
        price_gap = abs(last_close - float(live_price)) / max(float(live_price), 1.0)
        if price_gap > 0.25:
            return None

    latest_candle = candles[-1]
    latest_candle["close"] = float(live_price)
    latest_candle["high"] = max(float(latest_candle["high"]), float(live_price))
    latest_candle["low"] = min(float(latest_candle["low"]), float(live_price))

    # ---- Structured technical-analysis scanner logic ----
    try:
        closes = [float(c["close"]) for c in candles]
        highs = [float(c["high"]) for c in candles]
        lows = [float(c["low"]) for c in candles]
        volumes = [float(c.get("volume", 0.0)) for c in candles]

        current_price = closes[-1]
        prev_close = closes[-2]
        current_volume = volumes[-1]

        # 1) Basic liquidity filters
        #    - price filter (avoid illiquid penny names)
        #    - average volume filter using last 20 candles
        lookback_vol = min(20, len(volumes))
        avg_volume = sum(volumes[-lookback_vol:]) / float(lookback_vol)
        if current_price < 50:
            return None
        if avg_volume < 100_000:
            return None

        # 2) Build DataFrame for EMA/RSI style calculations
        import pandas as pd

        df = pd.DataFrame({"close": closes})

        # 3) Trend detection via EMAs
        ema20 = float(df["close"].ewm(span=20).mean().iloc[-1])
        ema50 = float(df["close"].ewm(span=50).mean().iloc[-1])

        if current_price > ema20 and ema20 > ema50:
            trend = "Uptrend"
        elif current_price < ema20 and ema20 < ema50:
            trend = "Downtrend"
        else:
            trend = "Sideways"

        # 4) Intraday VWAP based on all available candles
        cumulative_pv = 0.0
        cumulative_v = 0.0
        for o, h, l, c, v in zip(
            [float(c["open"]) for c in candles],
            highs,
            lows,
            closes,
            volumes,
        ):
            typical_price = (h + l + c) / 3.0
            cumulative_pv += typical_price * v
            cumulative_v += v
        vwap_value = (
            cumulative_pv / cumulative_v if cumulative_v > 0 else current_price
        )

        # 5) RSI(14) momentum
        delta = df["close"].diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)

        avg_gain = gain.rolling(14).mean().iloc[-1]
        avg_loss = loss.rolling(14).mean().iloc[-1]

        if avg_loss == 0:
            rsi = 100.0
        else:
            rs = avg_gain / avg_loss
            rsi = 100.0 - (100.0 / (1.0 + rs))

        # 6) Volume analysis: spike vs 20-period average
        volume_ratio = current_volume / avg_volume if avg_volume > 0 else 0.0

        # 7) Candle pattern detection on latest bar
        last = candles[-1]
        o = float(last["open"])
        h = float(last["high"])
        l = float(last["low"])
        c = float(last["close"])
        body = abs(c - o)
        rng = max(h - l, 0.0)
        upper_shadow = max(h - max(c, o), 0.0)
        lower_shadow = max(min(c, o) - l, 0.0)

        candle_pattern = None
        if rng > 0:
            body_ratio = body / rng
            # Marubozu: large body, tiny wicks
            if body_ratio > 0.8 and upper_shadow / rng < 0.1 and lower_shadow / rng < 0.1:
                candle_pattern = "Marubozu"
            # Doji: very small body relative to range
            elif body_ratio < 0.1:
                candle_pattern = "Doji"
            else:
                # Hammer: long lower shadow, small body near top
                if lower_shadow > body * 2 and upper_shadow < body * 0.3 and c > o:
                    candle_pattern = "Hammer"
                # Shooting star: long upper shadow, small body near bottom
                elif upper_shadow > body * 2 and lower_shadow < body * 0.3 and c < o:
                    candle_pattern = "Shooting Star"

        # 8) Pivot levels from previous candle
        pivot = None
        r1 = None
        s1 = None
        if len(candles) >= 2:
            prev = candles[-2]
            ph = float(prev["high"])
            pl = float(prev["low"])
            pc = float(prev["close"])
            pivot = (ph + pl + pc) / 3.0
            r1 = (2 * pivot) - pl
            s1 = (2 * pivot) - ph

        # 9) Breakout / breakdown vs last 15 highs/lows
        window = min(15, len(highs))
        breakout_level = max(highs[-window:])
        breakdown_level = min(lows[-window:])

        direction: str | None = None
        if current_price >= breakout_level:
            direction = "BUY"
        elif current_price <= breakdown_level:
            direction = "SELL"

        # Require price to be near pivot levels for stronger intraday context
        if direction == "BUY" and r1 is not None:
            if current_price < r1 * 0.99:
                direction = None
        if direction == "SELL" and s1 is not None:
            if current_price > s1 * 1.01:
                direction = None

        if direction is None:
            return None

        # 10) Scoring system (0–9)
        score = 0

        # Volume spike
        if volume_ratio > 1.5:
            score += 2

        # Breakout / breakdown strength
        if direction == "BUY" and current_price >= breakout_level:
            score += 3
        if direction == "SELL" and current_price <= breakdown_level:
            score += 3

        # Price vs VWAP
        if direction == "BUY" and current_price > vwap_value:
            score += 1
        if direction == "SELL" and current_price < vwap_value:
            score += 1

        # EMA trend alignment
        if direction == "BUY" and current_price > ema20 and ema20 > ema50:
            score += 1
        if direction == "SELL" and current_price < ema20 and ema20 < ema50:
            score += 1

        # RSI momentum
        if direction == "BUY" and rsi > 55:
            score += 1
        if direction == "SELL" and rsi < 45:
            score += 1

        # Strong candle pattern
        if candle_pattern in {"Marubozu", "Hammer", "Shooting Star"}:
            score += 1

        # Only keep strong setups
        if score < 6:
            return None

        # 11) Market trend filter (index-based bias)
        mode = "strict" if strict else "relaxed"
        if mode == "strict":
            if market_trend == "bullish" and direction == "SELL":
                return None
            if market_trend == "bearish" and direction == "BUY":
                return None

        # 12) Score requirement: strict vs relaxed
        if mode == "strict" and score < 6:
            return None
        if mode == "relaxed" and score < 3:
            return None

        # 13) Entry / SL / Targets based on breakout levels
        if direction == "BUY":
            entry = breakout_level * 1.001
            stop_loss = breakout_level * 0.99
            risk = entry - stop_loss
            if risk <= 0:
                return None
            target1 = entry + (risk * 2)
            target2 = entry + (risk * 3)
        else:  # SELL
            entry = breakdown_level * 0.999
            stop_loss = breakdown_level * 1.01
            risk = stop_loss - entry
            if risk <= 0:
                return None
            target1 = entry - (risk * 2)
            target2 = entry - (risk * 3)

        risk_reward = round(abs(target1 - entry) / risk, 2)

        confidence = _compute_confidence(score)
        explanation = _build_signal_explanation(
            symbol=normalized_symbol,
            direction=direction,
            score=float(score),
            volume_ratio=volume_ratio,
            rsi=float(rsi),
            market_trend=market_trend,
        )

        # Debug log for passed setups to help tuning in production
        try:
            log_info(
                f"SCAN-MARKET PASS {normalized_symbol} dir={direction} "
                f"score={score} conf={confidence} vol={volume_ratio:.2f} "
                f"rsi={float(rsi):.2f} trend={market_trend} vwap={vwap_value:.2f} "
                f"trend_state={trend} pattern={candle_pattern}"
            )
        except Exception:
            # Logging must never break the scanner
            pass

        # Persist signal snapshot for later performance analysis
        try:
            db = SessionLocal()
            try:
                row = ScannerSignal(
                    symbol=normalized_symbol,
                    signal=direction,
                    mode=mode,
                    timeframe=interval,
                    entry=entry,
                    stop_loss=stop_loss,
                    target1=target1,
                    target2=target2,
                    risk_reward=risk_reward,
                    score=float(score),
                    volume_ratio=volume_ratio,
                    rsi=float(rsi),
                    market_trend=market_trend,
                )
                db.add(row)
                db.commit()
            finally:
                db.close()
        except Exception:
            # Storing signals is best-effort only
            pass

        return {
            "symbol": normalized_symbol,
            "signal": direction,
            "price": round(current_price, 2),
            "entry": round(entry, 2),
            "stop_loss": round(stop_loss, 2),
            "target1": round(target1, 2),
            "target2": round(target2, 2),
            "risk_reward": risk_reward,
            "score": float(score),
            "volume_ratio": round(volume_ratio, 2),
            "rsi": round(float(rsi), 2),
            "trend": trend,
            "candle_pattern": candle_pattern,
            "mode": mode,
            "confidence": confidence,
            "explanation": explanation,
            "buy_trigger": round(breakout_level, 2),
            "sell_trigger": None,
            "timeframe": interval,
        }

    except Exception:
        return None


@app.get("/live-chart/{symbol}")
async def live_chart(symbol: str, interval: str = "5minute", max_candles: int = 180):
    try:
        normalized_symbol = symbol.strip().upper()
        if not normalized_symbol:
            return {"error": "Symbol is required"}

        market_status, market_message = _market_session_status()
        is_market_closed = market_status == "CLOSED"

        upstox_interval = _normalize_live_interval(interval)
        yf_interval = _upstox_to_yf_interval(upstox_interval)
        candle_limit = max(60, min(max_candles, 400))

        _, _, access_token = get_upstox_credentials()
        instrument_key = resolve_instrument_key(normalized_symbol)
        candles = []
        live_price = None

        if instrument_key and access_token:
            try:
                candles = fetch_recent_candles(
                    instrument_key=instrument_key,
                    interval=upstox_interval,
                    access_token=access_token,
                    lookback_days=10,
                    max_candles=candle_limit,
                )
                if candles:
                    live_price = float(candles[-1]["close"])
                    if not is_market_closed:
                        try:
                            live_price = get_live_price(instrument_key, access_token)
                        except Exception:
                            pass
            except Exception:
                candles = []
                live_price = None

        if not candles:
            candles = _fetch_recent_candles_for_symbol(
                normalized_symbol, max_candles=candle_limit, interval=yf_interval
            )
            if not candles:
                return {
                    "error": (
                        "No candle data available for this symbol. "
                        "Try another symbol or add Upstox instrument mapping."
                    ),
                    "symbol": normalized_symbol,
                }
            live_price = float(candles[-1]["close"])
            if not is_market_closed:
                try:
                    live_price = _get_live_price_for_symbol(normalized_symbol)
                except Exception:
                    pass

        strategy_data = prepare_live_strategy_data(candles, live_price)
        signal_payload = generate_signal(strategy_data)
        strategy_summary = summarize_strategy_points(strategy_data)
        trigger_levels = calculate_breakout_triggers(strategy_data)

        chart_candles = _format_chart_candles(candles, live_price)
        if not chart_candles:
            return {"error": "Chart data could not be prepared", "symbol": normalized_symbol}

        indicators = _build_indicator_series(chart_candles)

        signal = signal_payload.get("signal", "NO_TRADE")
        if signal == "NO_TRADE":
            message = (
                f"{market_message}. No valid setup for next trading session."
                if is_market_closed
                else "No valid setup according to strategy conditions."
            )
        elif is_market_closed:
            message = f"{market_message}. Setup generated for next trading session."
        else:
            message = signal_payload.get("message")

        levels = {
            "support": _safe_float(strategy_data.get("support")),
            "resistance": _safe_float(strategy_data.get("resistance")),
            "buy_trigger": signal_payload.get("buy_trigger")
            if signal_payload.get("buy_trigger") is not None
            else trigger_levels.get("buy_trigger"),
            "sell_trigger": signal_payload.get("sell_trigger")
            if signal_payload.get("sell_trigger") is not None
            else trigger_levels.get("sell_trigger"),
            "entry": _safe_float(signal_payload.get("entry")),
            "stop_loss": _safe_float(signal_payload.get("stop_loss")),
            "target1": _safe_float(signal_payload.get("target1")),
            "target2": _safe_float(signal_payload.get("target2")),
        }
        consolidation_boxes = _detect_consolidation_boxes(chart_candles)
        breakout_zones = _build_breakout_zones(chart_candles, levels, consolidation_boxes)
        zones = consolidation_boxes + breakout_zones

        return {
            "symbol": normalized_symbol,
            "interval": upstox_interval,
            "market_status": market_status,
            "message": message,
            "live_price": round(float(live_price), 2) if live_price is not None else None,
            "signal": signal,
            "candles": [
                {
                    "time": candle["time"],
                    "open": round(candle["open"], 2),
                    "high": round(candle["high"], 2),
                    "low": round(candle["low"], 2),
                    "close": round(candle["close"], 2),
                }
                for candle in chart_candles
            ],
            "indicators": indicators,
            "levels": {k: round(v, 2) for k, v in levels.items() if v is not None},
            "zones": zones,
            "strategies_used": strategy_summary["strategies_used"],
            "strategy_points": strategy_summary["strategy_points"],
        }
    except Exception as exc:
        return {"error": str(exc), "symbol": symbol.strip().upper()}


@app.get("/live-price/{symbol}")
def live_price(symbol: str):

    try:
        price = _get_live_price_for_symbol(symbol.upper())
        return {"symbol": symbol.upper(), "live_price": price}

    except Exception as e:
        return {"error": str(e)}


@limiter.limit("10/minute")
@cache(expire=60)
@app.get("/analyze", response_model=AnalyzeResponse)
async def analyze_endpoint(
    request: Request,
    stock: str,
    capital: float = 20000,
    risk_percent: float = 2,
):

    return analyze(stock=stock, capital=capital, risk_percent=risk_percent)


def analyze(stock: str, capital: float = 20000, risk_percent: float = 2):

    log_info(f"Live monitoring stock: {stock}")
    price = _get_live_price_for_symbol(stock.upper())

    response = AnalyzeResponse(
        stock=stock.upper(),
        price=price,
        market_regime="-",
        score=0,
        confidence_percent=0,
        decision="LIVE MONITORING",
        stop_loss=None,
        target=None,
        position_size=0,
    )

    # Return a plain dict so scan_universe can consume it directly
    return response.dict()


@app.get("/trades", response_model=TradesResponse)
async def get_trades():

    db = SessionLocal()
    try:
        trades = db.query(Trade).all()
    finally:
        db.close()

    return TradesResponse(trades=trades)


@app.get("/scanner-signals", response_model=ScannerSignalsResponse)
async def get_scanner_signals(limit: int = 100):
    """Return recent scanner signals for monitoring and basic analytics."""

    db = SessionLocal()
    try:
        rows = (
            db.query(ScannerSignal)
            .order_by(ScannerSignal.created_at.desc())
            .limit(max(1, min(limit, 500)))
            .all()
        )
    finally:
        db.close()

    return ScannerSignalsResponse(signals=rows)


from portfolio_scanner import PortfolioScanner


scanner = PortfolioScanner()


@app.get("/scan")
async def scan(timeframe: str = "5m"):

    try:
        return await scanner.scan(timeframe=timeframe)
    except Exception as e:
        return {"error": str(e)}


@app.get("/scan-market")
async def scan_market(
    timeframe: str = "5m",
    min_price: float = 50,
    limit: int = 10,
    universe_size: int = 300,
):
    start_ts = time_module.time()

    capped_universe = max(1, min(universe_size, 600))
    symbols = load_stock_universe(max_symbols=capped_universe)
    if not symbols:
        symbols = getattr(scanner, "watchlist", [])
    if not symbols:
        return []

    interval = _normalize_live_interval(timeframe)
    market_trend = _get_market_trend(interval)
    capped_limit = max(1, min(limit, 25))
    # Slightly higher concurrency for faster scans while remaining polite
    semaphore = asyncio.Semaphore(16)

    async def _run_single(symbol: str, strict: bool):
        async with semaphore:
            try:
                return await asyncio.to_thread(
                    _scan_market_symbol,
                    symbol,
                    interval,
                    min_price,
                    strict,
                    market_trend,
                )
            except Exception:
                return None

    async def _run_batch(batch_symbols: list[str], strict: bool, timeout: float | None):
        if not batch_symbols:
            return []

        tasks = [asyncio.create_task(_run_single(symbol, strict)) for symbol in batch_symbols]

        if timeout is not None:
            done, pending = await asyncio.wait(tasks, timeout=max(timeout, 0.0))
            for task in pending:
                task.cancel()
            results = []
            for task in done:
                if task.cancelled():
                    continue
                try:
                    results.append(task.result())
                except Exception:
                    continue
        else:
            results = []
            for task in tasks:
                try:
                    results.append(await task)
                except Exception:
                    continue

        return [item for item in results if isinstance(item, dict)]

    # ---- STRICT PASS (respecting global time budget) ----
    remaining_time = SCAN_MARKET_MAX_DURATION - (time_module.time() - start_ts)
    if remaining_time <= 0:
        return []

    setups = await _run_batch(symbols, strict=True, timeout=remaining_time)

    # ---- RELAXED PASS (only if needed and time remains) ----
    if len(setups) < capped_limit:
        remaining_time = SCAN_MARKET_MAX_DURATION - (time_module.time() - start_ts)
        if remaining_time <= 0:
            # Out of time: return whatever strict pass produced.
            result = setups[:capped_limit]
            try:
                elapsed = time_module.time() - start_ts
                log_info(
                    f"SCAN-MARKET completed (timeout-early): symbols={len(symbols)} "
                    f"returned={len(result)} timeframe={timeframe} "
                    f"trend={market_trend} duration={elapsed:.2f}s"
                )
            except Exception:
                pass
            return result

        strict_symbols = {item["symbol"] for item in setups}
        remaining = [
            symbol
            for symbol in symbols
            if str(symbol).strip().upper() not in strict_symbols
        ]
        relaxed_results = await _run_batch(remaining, strict=False, timeout=remaining_time)
        setups.extend(relaxed_results)

    # Rank by overall strength: strict mode, score, volume spike, then RSI.
    setups.sort(
        key=lambda item: (
            1 if item.get("mode") == "strict" else 0,
            item.get("score") if item.get("score") is not None else -1,
            item.get("volume_ratio") if item.get("volume_ratio") is not None else -1,
            item.get("rsi") if item.get("rsi") is not None else -1,
        ),
        reverse=True,
    )

    deduped = []
    seen_profiles = set()
    for item in setups:
        profile = (
            item.get("signal"),
            item.get("entry"),
            item.get("stop_loss"),
            item.get("target1"),
            item.get("target2"),
        )
        if profile in seen_profiles:
            continue
        seen_profiles.add(profile)
        deduped.append(item)

    result = deduped[:capped_limit]

    try:
        elapsed = time_module.time() - start_ts
        # Attach scan duration metadata to each item so the frontend can display it.
        for item in result:
            if isinstance(item, dict):
                item.setdefault("scan_duration", round(elapsed, 2))

        log_info(
            f"SCAN-MARKET completed: symbols={len(symbols)} "
            f"returned={len(result)} timeframe={timeframe} "
            f"trend={market_trend} duration={elapsed:.2f}s"
        )
    except Exception:
        # Logging must never break the endpoint
        pass

    return result


@app.get("/backtest")
async def backtest(
    symbol: str,
    timeframe: str = "5m",
    lookback_days: int = 60,
):

    if not symbol.strip():
        return {"error": "symbol is required"}

    if lookback_days <= 0:
        return {"error": "lookback_days must be positive"}

    stats = run_backtest(symbol.strip(), timeframe, lookback_days)

    return {"symbol": symbol.strip(), **stats}


@app.post("/run-backtest")
async def run_backtest_route(payload: StrategyBacktestRequest):
    if not payload.historical_data:
        return {"error": "No historical_data provided for backtest"}

    result = run_strategy_backtest(
        payload.historical_data,
        capital=payload.capital,
        risk_percent=payload.risk_percent,
    )
    return result


@app.post("/run-backtest-auto")
async def run_backtest_auto(request: AutoBacktestRequest):
    try:
        _, _, access_token = get_upstox_credentials()
        if not access_token:
            return {"error": "UPSTOX_ACCESS_TOKEN is not set in environment"}

        instrument_key = resolve_instrument_key(request.symbol)
        if not instrument_key:
            return {
                "error": (
                    f"Instrument not found for symbol '{request.symbol}'. "
                    f"Known symbols: {', '.join(sorted(SYMBOL_MAP.keys()))}. "
                    "Or pass instrument key directly, e.g. NSE_EQ|INE002A01018."
                )
            }

        candles = fetch_upstox_historical_data(
            instrument_key,
            request.interval,
            request.start_date,
            request.end_date,
            access_token,
        )
        enriched_data = prepare_strategy_data(candles)
        result = run_strategy_backtest(
            enriched_data,
            capital=request.capital,
            risk_percent=request.risk_percent,
        )
        return {
            "symbol": request.symbol.upper(),
            "instrument_key": instrument_key,
            "interval": request.interval,
            "start_date": request.start_date,
            "end_date": request.end_date,
            "candles_fetched": len(candles),
            "strategy_rows": len(enriched_data),
            **result,
        }
    except Exception as exc:
        return {"error": str(exc)}


@app.get("/upstox/profile-test")
async def test_upstox_connection():
    _, _, access_token = get_upstox_credentials()
    if not access_token:
        return {"error": "UPSTOX_ACCESS_TOKEN is not set in environment"}

    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {access_token}",
    }

    try:
        response = requests.get(
            "https://api.upstox.com/v2/user/profile",
            headers=headers,
            timeout=30,
        )
        payload = response.json() if response.content else {}
        return {"status_code": response.status_code, "response": payload}
    except Exception as exc:
        return {"error": str(exc)}


@app.get("/dashboard")
async def dashboard_summary(symbol: str = "TCS"):
    try:
        price = _get_live_price_for_symbol(symbol.upper())
        return {
            "symbol": symbol.upper(),
            "live_price": price,
            "status": "LIVE_MONITORING",
        }
    except Exception as e:
        return {
            "symbol": symbol.upper(),
            "live_price": None,
            "status": "LIVE_MONITORING",
            "error": str(e),
        }


def approve_trade(account: PaperAccount, entry: float, stop: float, qty: int):

    if kill_switch.check(account):
        return False, "Kill switch triggered: trading halted"

    risk_amount = abs(entry - stop) * qty
    allowed, message = risk_gate.validate_trade(account, risk_amount)
    return allowed, message


def monitor_live_price(account: PaperAccount, stock: str, current_price: float):

    update_trades(account, stock, current_price)

    return {
        "equity": account.equity,
        "open_positions": len(account.open_positions),
        "daily_pnl": account.daily_pnl,
    }


@app.post("/confirm-trade")
async def confirm_trade(trade_data: dict):

    stock = trade_data["stock"]
    entry = trade_data["entry"]
    stop = trade_data["stop"]
    target = trade_data["target"]
    qty = trade_data["qty"]

    allowed, message = approve_trade(account, entry, stop, qty)

    if not allowed:
        return {"status": "blocked", "reason": message}

    # Open simulated trade in system (manual broker execution assumed)
    open_trade(account, stock, "BUY", entry, stop, target, qty)

    return {"status": "approved", "message": "Trade confirmed manually"}


@app.get("/execution-status")
async def execution_status():

    return {
        "equity": account.equity,
        "daily_pnl": account.daily_pnl,
        "open_positions": len(account.open_positions),
        "closed_trades": len(account.closed_trades),
    }
