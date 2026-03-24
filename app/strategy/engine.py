from .market_mode import detect_market_mode
from .scanner import pass_scanner_filter
from .trend import trend_alignment
from .breakout import breakout_check
from .risk import calculate_risk_levels
from .scoring import calculate_score, classify_signal

BREAKOUT_TRIGGER_BUFFER = 0.002  # 0.2%


def _to_float(value):
    try:
        if value is None:
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _fmt_num(value, digits=2):
    numeric = _to_float(value)
    if numeric is None:
        return "-"
    return f"{numeric:.{digits}f}"


def calculate_breakout_triggers(data, buffer_pct=BREAKOUT_TRIGGER_BUFFER):
    resistance = _to_float(data.get("resistance"))
    support = _to_float(data.get("support"))

    if resistance is None or support is None:
        return {}

    if resistance <= 0 or support <= 0:
        return {}

    return {
        "buy_trigger": round(resistance * (1 + buffer_pct), 2),
        "sell_trigger": round(support * (1 - buffer_pct), 2),
    }


def summarize_strategy_points(data):
    strategies_used = [
        "Market Mode (ADX + candle range)",
        "Scanner (Volume, Day Change, ATR)",
        "Trend Alignment (EMA20/EMA50 + VWAP)",
        "Breakout Check (Support/Resistance + RSI + Volume + Candle Strength)",
        "Risk Engine (Swing SL + Target + RR)",
        "Scoring Engine",
    ]

    market_mode = detect_market_mode(data)
    scanner_passed, scanner_reason = pass_scanner_filter(data)
    direction, trend_reason = trend_alignment(data)

    breakout_valid = False
    breakout_reason = "Skipped (trend not aligned)"
    if direction in {"BUY", "SELL"}:
        breakout_valid, breakout_reason = breakout_check(data, direction)

    risk_data = None
    risk_reason = "Skipped (breakout not confirmed)"
    if breakout_valid and direction in {"BUY", "SELL"}:
        risk_data, risk_reason = calculate_risk_levels(data, direction)

    score = None
    score_class = "NOT_GOOD_FOR_TRADE"
    if risk_data is not None and direction in {"BUY", "SELL"}:
        score = calculate_score(data, direction, market_mode)
        score_class = classify_signal(direction, score)

    volume = _to_float(data.get("volume")) or 0.0
    avg_volume = _to_float(data.get("avg_volume")) or 0.0
    volume_ratio = (volume / avg_volume) if avg_volume > 0 else 0.0

    adx = data.get("adx")
    day_change = _to_float(data.get("day_change")) or 0.0
    atr = _to_float(data.get("atr")) or 0.0
    ema20 = data.get("ema20")
    ema50 = data.get("ema50")
    price = data.get("price")
    vwap = data.get("vwap")
    rsi = data.get("rsi")
    candle_body = _to_float(data.get("candle_body")) or 0.0
    candle_range = _to_float(data.get("candle_range")) or 0.0
    body_ratio = (candle_body / candle_range) if candle_range > 0 else 0.0

    points = [
        f"Market Mode: {market_mode} (ADX {_fmt_num(adx)})",
        f"Scanner Result: {scanner_reason} ({'PASS' if scanner_passed else 'FAIL'})",
        (
            "Scanner Volume: "
            f"{_fmt_num(volume, 0)} / {_fmt_num(avg_volume, 0)} ({_fmt_num(volume_ratio)}x) "
            f"(Need >= 1.20x) -> {'PASS' if volume_ratio >= 1.2 else 'FAIL'}"
        ),
        (
            f"Scanner Day Change: {_fmt_num(day_change)}% (Need >= 1.00%) "
            f"-> {'PASS' if abs(day_change) >= 1 else 'FAIL'}"
        ),
        (
            f"Scanner ATR: {_fmt_num(atr)} (Need > 0) "
            f"-> {'PASS' if atr > 0 else 'FAIL'}"
        ),
        (
            f"Trend: EMA20 {_fmt_num(ema20)} vs EMA50 {_fmt_num(ema50)}, "
            f"Price {_fmt_num(price)} vs VWAP {_fmt_num(vwap)} -> "
            f"{direction if direction in {'BUY', 'SELL'} else 'NONE'} "
            f"({'PASS' if direction in {'BUY', 'SELL'} else 'FAIL'})"
        ),
        f"Trend Result: {trend_reason}",
        (
            f"Breakout: {breakout_reason} -> "
            f"{'PASS' if breakout_valid else 'FAIL'}"
        ),
        (
            f"RSI: {_fmt_num(rsi)} (BUY band 55-70, SELL band 30-45)"
        ),
        (
            f"Candle Strength: body/range = {_fmt_num(body_ratio)} "
            f"(Need >= 0.60)"
        ),
        (
            f"Risk Engine: {risk_reason} -> "
            f"{'PASS' if risk_data is not None else 'FAIL'}"
        ),
    ]

    if score is not None:
        points.append(
            f"Score: {_fmt_num(score, 0)}/100 -> {score_class}"
        )

    triggers = calculate_breakout_triggers(data)
    if triggers:
        points.append(
            "Trigger Levels: "
            f"BUY above {_fmt_num(triggers['buy_trigger'])} | "
            f"SELL below {_fmt_num(triggers['sell_trigger'])}"
        )

    return {
        "market_mode": market_mode,
        "strategies_used": strategies_used,
        "strategy_points": points,
    }


def generate_signal(data):
    triggers = calculate_breakout_triggers(data)
    market_mode = detect_market_mode(data)
    scanner_passed, _ = pass_scanner_filter(data)

    if not scanner_passed:
        return {"signal": "NO_TRADE", **triggers}

    direction, _ = trend_alignment(data)

    if direction == "NONE":
        return {"signal": "NO_TRADE", **triggers}

    breakout_valid, _ = breakout_check(data, direction)

    if not breakout_valid:
        return {"signal": "NO_TRADE", **triggers}

    risk_data, _ = calculate_risk_levels(data, direction)

    if risk_data is None:
        return {"signal": "NO_TRADE", **triggers}

    score = calculate_score(data, direction, market_mode)
    final_signal = classify_signal(direction, score)

    if final_signal in {"BUY", "STRONG_BUY"}:
        return {
            "signal": "BUY",
            "entry": risk_data["entry"],
            "stop_loss": risk_data["stop_loss"],
            "target1": risk_data["target1"],
            "target2": risk_data["target2"],
            "risk_reward": risk_data["risk_reward"],
        }

    if final_signal in {"SELL", "STRONG_SELL"}:
        return {
            "signal": "SELL",
            "entry": risk_data["entry"],
            "stop_loss": risk_data["stop_loss"],
            "target1": risk_data["target1"],
            "target2": risk_data["target2"],
            "risk_reward": risk_data["risk_reward"],
        }

    return {"signal": "NO_TRADE", **triggers}
