def calculate_score(data, direction, market_mode):
    score = 0

    # Volume strength
    if data.get("volume", 0) >= data.get("avg_volume", 1) * 2:
        score += 20

    # Trend strength
    if direction == "BUY" and data.get("ema20") > data.get("ema50"):
        score += 15
    if direction == "SELL" and data.get("ema20") < data.get("ema50"):
        score += 15

    # VWAP alignment
    if direction == "BUY" and data.get("price") > data.get("vwap"):
        score += 15
    if direction == "SELL" and data.get("price") < data.get("vwap"):
        score += 15

    # RSI strength
    rsi = data.get("rsi", 50)
    if direction == "BUY" and 55 <= rsi <= 70:
        score += 10
    if direction == "SELL" and 30 <= rsi <= 45:
        score += 10

    # Breakout weight
    score += 25

    # Market condition bonus
    if market_mode == "TRENDING":
        score += 15
    if market_mode == "SIDEWAYS":
        score -= 20

    return max(0, min(score, 100))


def classify_signal(direction, score):
    if score >= 80:
        return f"STRONG_{direction}"
    if score >= 60:
        return direction
    return "NOT_GOOD_FOR_TRADE"
