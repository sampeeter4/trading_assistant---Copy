import pandas as pd
import numpy as np


class MarketEngine:

    def __init__(self):
        pass

    # -------------------------------------------------
    # 1️⃣ TREND DIRECTION (EMA 50 / EMA 200)
    # -------------------------------------------------
    def trend_direction(self, df):

        ema50 = df["EMA_50"].iloc[-1]
        ema200 = df["EMA_200"].iloc[-1]
        price = df["Close"].iloc[-1]

        if ema50 > ema200 and price > ema50:
            return "bullish", 1
        elif ema50 < ema200 and price < ema50:
            return "bearish", -1
        else:
            return "neutral", 0


    # -------------------------------------------------
    # 2️⃣ TREND STRENGTH (ADX)
    # -------------------------------------------------
    def trend_strength(self, df):

        adx = df["ADX"].iloc[-1]

        if adx >= 25:
            return "strong", 1
        elif adx >= 20:
            return "moderate", 0
        else:
            return "weak", -1


    # -------------------------------------------------
    # 3️⃣ VOLATILITY STATE (ATR Expansion)
    # -------------------------------------------------
    def volatility_state(self, df):

        atr = df["ATR"]
        current_atr = atr.iloc[-1]
        atr_mean = atr.rolling(50).mean().iloc[-1]

        if current_atr > atr_mean:
            return "expanding", 1
        else:
            return "contracting", -1


    # -------------------------------------------------
    # 4️⃣ BOLLINGER BAND WIDTH (Compression)
    # -------------------------------------------------
    def bb_width_state(self, df):

        bb_width = (df["BB_upper"] - df["BB_lower"]) / df["Close"]
        current = bb_width.iloc[-1]
        avg_width = bb_width.rolling(20).mean().iloc[-1]

        if current > avg_width:
            return "wide", 1
        else:
            return "narrow", -1


    # -------------------------------------------------
    # 5️⃣ FINAL MARKET REGIME
    # -------------------------------------------------
    def market_regime(self, trend_dir, strength, vol_state):

        if trend_dir == "bullish" and strength == "strong":
            return "Trending Bullish"

        if trend_dir == "bearish" and strength == "strong":
            return "Trending Bearish"

        if vol_state == "contracting":
            return "Sideways / Low Volatility"

        return "Mixed / Transition"


    # -------------------------------------------------
    # MASTER ANALYSIS FUNCTION
    # -------------------------------------------------
    def analyze_market(self, df):

        trend_dir, trend_score = self.trend_direction(df)
        strength_label, strength_score = self.trend_strength(df)
        vol_label, vol_score = self.volatility_state(df)
        bb_label, bb_score = self.bb_width_state(df)

        regime = self.market_regime(trend_dir, strength_label, vol_label)

        return {
            "trend_direction": trend_dir,
            "trend_strength": strength_label,
            "volatility_state": vol_label,
            "bb_width_state": bb_label,
            "market_regime": regime,
            "scores": {
                "trend": trend_score,
                "strength": strength_score,
                "volatility": vol_score,
                "bb_width": bb_score
            }
        }
