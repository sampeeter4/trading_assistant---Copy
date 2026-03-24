class AdvancedStructureEngine:
    def analyze(self, df):
        if df is None or df.empty or len(df) < 5:
            return {
                "advanced_structure_score": 0,
                "structure_type": "Neutral",
            }

        score = 0
        structure_type = "Neutral"

        highs = df["High"]
        lows = df["Low"]

        hh = highs.iloc[-1] > highs.iloc[-3]
        hl = lows.iloc[-1] > lows.iloc[-3]

        lh = highs.iloc[-1] < highs.iloc[-3]
        ll = lows.iloc[-1] < lows.iloc[-3]

        # Bullish structure: higher high + higher low
        if hh and hl:
            score += 3
            structure_type = "HH-HL (Bullish)"

        # Bearish structure: lower high + lower low
        elif lh and ll:
            score -= 3
            structure_type = "LH-LL (Bearish)"

        # Break of structure (last close versus prior 4-candle range)
        previous_high = highs.iloc[-5:-1].max()
        previous_low = lows.iloc[-5:-1].min()
        current_close = df["Close"].iloc[-1]

        if current_close > previous_high:
            score += 2
            structure_type = "Bullish BOS"
        elif current_close < previous_low:
            score -= 2
            structure_type = "Bearish BOS"

        # Simple CHoCH proxy: conflicting HH with LL
        if hh and ll:
            structure_type = "Volatile / CHoCH"
            score += 0

        return {
            "advanced_structure_score": score,
            "structure_type": structure_type,
        }
