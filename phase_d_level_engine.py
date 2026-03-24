import pandas as pd


class LevelEngine:

    def __init__(self):
        pass

    # -------------------------------------------------
    # 1️⃣ Previous Day Levels
    # -------------------------------------------------
    def previous_day_levels(self, df_daily):

        prev_day = df_daily.iloc[-2]

        return {
            "PDH": prev_day["High"],
            "PDL": prev_day["Low"],
            "PDC": prev_day["Close"],
        }

    # -------------------------------------------------
    # 2️⃣ Classic Pivot Points
    # -------------------------------------------------
    def pivot_points(self, df_daily):

        prev_day = df_daily.iloc[-2]

        high = prev_day["High"]
        low = prev_day["Low"]
        close = prev_day["Close"]

        pivot = (high + low + close) / 3
        r1 = 2 * pivot - low
        s1 = 2 * pivot - high

        return {
            "Pivot": pivot,
            "R1": r1,
            "S1": s1,
        }

    # -------------------------------------------------
    # 3️⃣ CPR (Central Pivot Range)
    # -------------------------------------------------
    def cpr_levels(self, df_daily):

        prev_day = df_daily.iloc[-2]

        high = prev_day["High"]
        low = prev_day["Low"]
        close = prev_day["Close"]

        pivot = (high + low + close) / 3
        bc = (high + low) / 2
        tc = pivot * 2 - bc

        return {
            "CPR_Pivot": pivot,
            "CPR_TC": tc,
            "CPR_BC": bc,
        }

    # -------------------------------------------------
    # 4️⃣ Opening Range Breakout (First 15 min)
    # -------------------------------------------------
    def opening_range(self, df_intraday, minutes=15):

        opening_candles = df_intraday.head(minutes)

        orb_high = opening_candles["High"].max()
        orb_low = opening_candles["Low"].min()

        return {
            "ORB_High": orb_high,
            "ORB_Low": orb_low,
        }

    # -------------------------------------------------
    # 5️⃣ Level Interaction Detection
    # -------------------------------------------------
    def level_interaction(self, df_intraday, levels):

        price = df_intraday["Close"].iloc[-1]

        interaction_score = 0
        near_level = None

        for level_name, level_value in levels.items():

            if abs(price - level_value) / price < 0.002:  # within 0.2%
                interaction_score += 1
                near_level = level_name

        return near_level, interaction_score

    # -------------------------------------------------
    # MASTER LEVEL ANALYSIS
    # -------------------------------------------------
    def analyze_levels(self, df_intraday, df_daily):

        pd_levels = self.previous_day_levels(df_daily)
        pivot_levels = self.pivot_points(df_daily)
        cpr = self.cpr_levels(df_daily)
        orb = self.opening_range(df_intraday)

        # Combine all levels
        all_levels = {**pd_levels, **pivot_levels, **cpr, **orb}

        near_level, level_score = self.level_interaction(df_intraday, all_levels)

        if level_score > 0:
            context_bias = "At Key Level"
        else:
            context_bias = "No Major Level Nearby"

        return {
            "previous_day": pd_levels,
            "pivot_levels": pivot_levels,
            "cpr_levels": cpr,
            "opening_range": orb,
            "nearest_level": near_level,
            "level_context": context_bias,
            "level_score": level_score,
        }
