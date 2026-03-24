class BreakoutEngine:
    def analyze(self, df_intraday, df_daily):
        # Defensive fallback for sparse/missing market data.
        if df_intraday is None or df_intraday.empty:
            return {
                "breakout_score": 0,
                "breakout_type": "None",
            }

        current = df_intraday.iloc[-1]
        score = 0
        breakout_type = "None"

        # 1) Previous Day High/Low breakout
        if (
            df_daily is not None
            and len(df_daily) >= 2
            and "High" in df_daily
            and "Low" in df_daily
        ):
            prev_day_high = df_daily["High"].iloc[-2]
            prev_day_low = df_daily["Low"].iloc[-2]

            if current["Close"] > prev_day_high:
                score += 3
                breakout_type = "PDH Breakout"
            elif current["Close"] < prev_day_low:
                score -= 3
                breakout_type = "PDL Breakdown"

        # 2) Opening Range Breakout (first 15 minutes => 3 x 5m candles)
        if len(df_intraday) >= 3:
            opening_range = df_intraday.head(3)
            orb_high = opening_range["High"].max()
            orb_low = opening_range["Low"].min()

            if current["Close"] > orb_high:
                score += 2
                breakout_type = "ORB High Break"
            elif current["Close"] < orb_low:
                score -= 2
                breakout_type = "ORB Low Break"

        # 3) Intraday Range Expansion
        if len(df_intraday) >= 21:
            recent_range = df_intraday["High"].rolling(20).max().iloc[-2]
            recent_low = df_intraday["Low"].rolling(20).min().iloc[-2]

            if recent_range == recent_range and current["Close"] > recent_range:
                score += 1
            if recent_low == recent_low and current["Close"] < recent_low:
                score -= 1

        # 4) Volume confirmation
        if len(df_intraday) >= 20:
            avg_volume = df_intraday["Volume"].rolling(20).mean().iloc[-1]
            if avg_volume == avg_volume and avg_volume > 0 and current["Volume"] > avg_volume:
                score += 1

        return {
            "breakout_score": score,
            "breakout_type": breakout_type,
        }
