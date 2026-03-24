class CandleEngine:

    def __init__(self):
        pass

    # -------------------------------------------------
    # Helper Functions
    # -------------------------------------------------
    def body_size(self, candle):
        return abs(candle["Close"] - candle["Open"])

    def candle_range(self, candle):
        return candle["High"] - candle["Low"]

    # -------------------------------------------------
    # 1️⃣ Hammer
    # -------------------------------------------------
    def is_hammer(self, candle):
        body = self.body_size(candle)
        lower_wick = min(candle["Open"], candle["Close"]) - candle["Low"]
        upper_wick = candle["High"] - max(candle["Open"], candle["Close"])

        if lower_wick > body * 2 and upper_wick < body:
            return True
        return False

    # -------------------------------------------------
    # 2️⃣ Shooting Star
    # -------------------------------------------------
    def is_shooting_star(self, candle):
        body = self.body_size(candle)
        upper_wick = candle["High"] - max(candle["Open"], candle["Close"])
        lower_wick = min(candle["Open"], candle["Close"]) - candle["Low"]

        if upper_wick > body * 2 and lower_wick < body:
            return True
        return False

    # -------------------------------------------------
    # 3️⃣ Bullish Engulfing
    # -------------------------------------------------
    def bullish_engulfing(self, prev, current):
        return (
            prev["Close"] < prev["Open"]
            and current["Close"] > current["Open"]
            and current["Close"] > prev["Open"]
            and current["Open"] < prev["Close"]
        )

    # -------------------------------------------------
    # 4️⃣ Bearish Engulfing
    # -------------------------------------------------
    def bearish_engulfing(self, prev, current):
        return (
            prev["Close"] > prev["Open"]
            and current["Close"] < current["Open"]
            and current["Open"] > prev["Close"]
            and current["Close"] < prev["Open"]
        )

    # -------------------------------------------------
    # 5️⃣ Inside Bar
    # -------------------------------------------------
    def inside_bar(self, prev, current):
        return current["High"] < prev["High"] and current["Low"] > prev["Low"]

    # -------------------------------------------------
    # 6️⃣ Outside Bar
    # -------------------------------------------------
    def outside_bar(self, prev, current):
        return current["High"] > prev["High"] and current["Low"] < prev["Low"]

    # -------------------------------------------------
    # MASTER CANDLE ANALYSIS
    # -------------------------------------------------
    def analyze_candle(self, df):

        current = df.iloc[-1]
        prev = df.iloc[-2]

        patterns = []
        score = 0

        if self.is_hammer(current):
            patterns.append("Hammer")
            score += 1

        if self.is_shooting_star(current):
            patterns.append("Shooting Star")
            score -= 1

        if self.bullish_engulfing(prev, current):
            patterns.append("Bullish Engulfing")
            score += 2

        if self.bearish_engulfing(prev, current):
            patterns.append("Bearish Engulfing")
            score -= 2

        if self.inside_bar(prev, current):
            patterns.append("Inside Bar")
            score += 1

        if self.outside_bar(prev, current):
            patterns.append("Outside Bar")
            score += 1

        if score > 0:
            bias = "Bullish Trigger"
        elif score < 0:
            bias = "Bearish Trigger"
        else:
            bias = "No Trigger"

        return {
            "patterns_detected": patterns,
            "candle_bias": bias,
            "candle_score": score,
        }
