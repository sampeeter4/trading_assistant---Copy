import pandas as pd


class StructureEngine:

    def __init__(self, lookback=3):
        self.lookback = lookback

    # -------------------------------------------------
    # 1️⃣ Detect Swing High / Swing Low
    # -------------------------------------------------
    def detect_swings(self, df):

        df = df.copy()

        df["swing_high"] = (
            df["High"] ==
            df["High"].rolling(self.lookback * 2 + 1, center=True).max()
        )

        df["swing_low"] = (
            df["Low"] ==
            df["Low"].rolling(self.lookback * 2 + 1, center=True).min()
        )

        return df


    # -------------------------------------------------
    # 2️⃣ Higher High / Lower Low Logic
    # -------------------------------------------------
    def hh_ll_logic(self, df):

        df = df.copy()

        swing_highs = df[df["swing_high"]]["High"]
        swing_lows = df[df["swing_low"]]["Low"]

        if len(swing_highs) >= 2 and len(swing_lows) >= 2:

            last_high = swing_highs.iloc[-1]
            prev_high = swing_highs.iloc[-2]

            last_low = swing_lows.iloc[-1]
            prev_low = swing_lows.iloc[-2]

            if last_high > prev_high and last_low > prev_low:
                return "bullish_structure", 1

            if last_high < prev_high and last_low < prev_low:
                return "bearish_structure", -1

        return "neutral_structure", 0


    # -------------------------------------------------
    # 3️⃣ Break of Structure (BOS)
    # -------------------------------------------------
    def detect_bos(self, df):

        df = df.copy()

        last_swing_high = df[df["swing_high"]]["High"]
        last_swing_low = df[df["swing_low"]]["Low"]

        if len(last_swing_high) > 0:
            if df["Close"].iloc[-1] > last_swing_high.iloc[-1]:
                return "bullish_bos", 1

        if len(last_swing_low) > 0:
            if df["Close"].iloc[-1] < last_swing_low.iloc[-1]:
                return "bearish_bos", -1

        return "no_bos", 0


    # -------------------------------------------------
    # 4️⃣ Liquidity Sweep Detection
    # -------------------------------------------------
    def detect_liquidity_sweep(self, df):

        prev_high = df["High"].iloc[-2]
        prev_low = df["Low"].iloc[-2]

        current_high = df["High"].iloc[-1]
        current_low = df["Low"].iloc[-1]
        current_close = df["Close"].iloc[-1]

        if current_high > prev_high and current_close < prev_high:
            return "bull_trap", -1

        if current_low < prev_low and current_close > prev_low:
            return "bear_trap", 1

        return "no_sweep", 0


    # -------------------------------------------------
    # 5️⃣ Previous Day Levels
    # -------------------------------------------------
    def previous_day_levels(self, df_daily):

        prev_day = df_daily.iloc[-2]

        return {
            "PDH": prev_day["High"],
            "PDL": prev_day["Low"],
            "PDC": prev_day["Close"]
        }


    # -------------------------------------------------
    # MASTER STRUCTURE ANALYSIS
    # -------------------------------------------------
    def analyze_structure(self, df_intraday, df_daily):

        df_intraday = self.detect_swings(df_intraday)

        structure_label, structure_score = self.hh_ll_logic(df_intraday)
        bos_label, bos_score = self.detect_bos(df_intraday)
        sweep_label, sweep_score = self.detect_liquidity_sweep(df_intraday)

        pd_levels = self.previous_day_levels(df_daily)

        total_structure_score = structure_score + bos_score + sweep_score

        if total_structure_score > 0:
            final_bias = "Bullish"
        elif total_structure_score < 0:
            final_bias = "Bearish"
        else:
            final_bias = "Neutral"

        return {
            "structure_type": structure_label,
            "bos": bos_label,
            "liquidity_event": sweep_label,
            "previous_day_levels": pd_levels,
            "structure_bias": final_bias,
            "structure_score": total_structure_score
        }
