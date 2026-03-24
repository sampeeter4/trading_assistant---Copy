from data import get_intraday_data, get_daily_data, apply_indicators
from strategy_engine import StrategyEngine


engine = StrategyEngine()


def _placeholder_response(symbol: str, price, result: dict) -> dict:
    safe_price = round(float(price), 2) if price is not None else None
    return {
        "symbol": symbol,
        "price": safe_price,
        "market": {},
        "structure": {},
        "advanced_structure": {},
        "momentum": {},
        "levels": {},
        "candle": {},
        "breakout": {},
        "probability": 0,
        "confidence": result["confidence"],
        "decision": result["decision"],
        "scores": {},
        "risk": None,
        "entry": result["entry"],
        "stop_loss": result["stop_loss"],
        "target": result["target"],
    }


def analyze_stock(
    symbol: str,
    timeframe: str = "5m",
    capital: float = 100000,
) -> dict:
    result = engine.run(None)
    df_intraday = get_intraday_data(symbol, interval=timeframe)
    _ = get_daily_data(symbol)

    if df_intraday is None or df_intraday.empty:
        return _placeholder_response(symbol, None, result)

    raw_price = None
    if "Close" in df_intraday.columns and not df_intraday["Close"].empty:
        raw_price = df_intraday["Close"].iloc[-1]

    try:
        df_intraday = apply_indicators(df_intraday)
    except Exception:
        return _placeholder_response(symbol, raw_price, result)

    if df_intraday is None or df_intraday.empty:
        return _placeholder_response(symbol, raw_price, result)

    current_price = df_intraday["Close"].iloc[-1]
    return _placeholder_response(symbol, current_price, result)
