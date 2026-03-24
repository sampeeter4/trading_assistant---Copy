import pandas as pd
import numpy as np


class StructureEngine:

    def __init__(self, lookback=3):
        self.lookback = lookback

    # --------------------------------------------------
    # 1️⃣ Swing High / Low Detection
    # --------------------------------------------------
    def detect_swings(self, df):
        df = df.copy()

        df["swing_high"] = (
            df["High"]
            == df["High"].rolling(window=self.lookback * 2 + 1, center=True).max()
        )

        df["swing_low"] = (
            df["Low"]
            == df["Low"].rolling(window=self.lookback * 2 + 1, center=True).min()
        )

        return df

    # --------------------------------------------------
    # 2️⃣ Break of Structure (BOS)
    # --------------------------------------------------
    def detect_bos(self, df):
        df = df.copy()

        last_high = None
        last_low = None

        df["bos"] = None

        for i in range(len(df)):
            if df.iloc[i]["swing_high"]:
                last_high = df.iloc[i]["High"]

            if df.iloc[i]["swing_low"]:
                last_low = df.iloc[i]["Low"]

            if last_high and df.iloc[i]["Close"] > last_high:
                df.at[df.index[i], "bos"] = "bullish"

            if last_low and df.iloc[i]["Close"] < last_low:
                df.at[df.index[i], "bos"] = "bearish"

        return df

    # --------------------------------------------------
    # 3️⃣ Change of Character (CHOCH)
    # --------------------------------------------------
    def detect_choch(self, df):
        df = df.copy()
        df["choch"] = None

        trend = None

        for i in range(1, len(df)):
            if df.iloc[i]["bos"] == "bullish":
                if trend == "bearish":
                    df.at[df.index[i], "choch"] = "bullish_reversal"
                trend = "bullish"

            elif df.iloc[i]["bos"] == "bearish":
                if trend == "bullish":
                    df.at[df.index[i], "choch"] = "bearish_reversal"
                trend = "bearish"

        return df

    # --------------------------------------------------
    # 4️⃣ Range Detection
    # --------------------------------------------------
    def detect_range(self, df, threshold=0.01):
        df = df.copy()

        rolling_high = df["High"].rolling(20).max()
        rolling_low = df["Low"].rolling(20).min()

        range_percent = (rolling_high - rolling_low) / rolling_low

        df["is_range"] = range_percent < threshold

        return df

    # --------------------------------------------------
    # 5️⃣ Liquidity Sweep Detection
    # --------------------------------------------------
    def detect_liquidity_sweep(self, df):
        df = df.copy()
        df["liquidity_sweep"] = None

        for i in range(2, len(df)):
            prev_high = df.iloc[i - 1]["High"]
            prev_low = df.iloc[i - 1]["Low"]

            current_high = df.iloc[i]["High"]
            current_low = df.iloc[i]["Low"]
            current_close = df.iloc[i]["Close"]

            # Sweep above high but close below (bull trap)
            if current_high > prev_high and current_close < prev_high:
                df.at[df.index[i], "liquidity_sweep"] = "bull_trap"

            # Sweep below low but close above (bear trap)
            elif current_low < prev_low and current_close > prev_low:
                df.at[df.index[i], "liquidity_sweep"] = "bear_trap"

        return df

    # --------------------------------------------------
    # 6️⃣ Overall Structure Bias
    # --------------------------------------------------
    def structure_bias(self, df):
        latest = df.iloc[-1]

        score = 0

        if latest["bos"] == "bullish":
            score += 2
        elif latest["bos"] == "bearish":
            score -= 2

        if latest["choch"] == "bullish_reversal":
            score += 1
        elif latest["choch"] == "bearish_reversal":
            score -= 1

        if latest["liquidity_sweep"] == "bear_trap":
            score += 1
        elif latest["liquidity_sweep"] == "bull_trap":
            score -= 1

        if latest["is_range"]:
            score -= 1  # reduce confidence in range

        if score > 0:
            return "bullish_structure", score
        elif score < 0:
            return "bearish_structure", score
        else:
            return "neutral_structure", score
