import pandas as pd


class MomentumEngine:

    def __init__(self):
        pass

    # -------------------------------------------------
    # 1️⃣ RSI Momentum
    # -------------------------------------------------
    def rsi_signal(self, df):

        rsi = df["RSI"].iloc[-1]

        if rsi > 60:
            return "bullish_rsi", 1
        elif rsi < 40:
            return "bearish_rsi", -1
        else:
            return "neutral_rsi", 0


    # -------------------------------------------------
    # 2️⃣ MACD Signal
    # -------------------------------------------------
    def macd_signal(self, df):

        macd = df["MACD"].iloc[-1]
        signal = df["MACD_signal"].iloc[-1]

        if macd > signal:
            return "bullish_macd", 1
        elif macd < signal:
            return "bearish_macd", -1
        else:
            return "neutral_macd", 0


    # -------------------------------------------------
    # 3️⃣ Stochastic RSI
    # -------------------------------------------------
    def stochastic_signal(self, df):

        stoch = df["STOCH_RSI"].iloc[-1]

        if stoch > 0.8:
            return "overbought", -1
        elif stoch < 0.2:
            return "oversold", 1
        else:
            return "neutral_stoch", 0


    # -------------------------------------------------
    # 4️⃣ Volume Confirmation
    # -------------------------------------------------
    def volume_confirmation(self, df):

        current_volume = df["Volume"].iloc[-1]
        avg_volume = df["Volume"].rolling(20).mean().iloc[-1]

        if current_volume > 1.5 * avg_volume:
            return "strong_volume", 1
        else:
            return "weak_volume", 0


    # -------------------------------------------------
    # 5️⃣ VWAP Position
    # -------------------------------------------------
    def vwap_position(self, df):

        price = df["Close"].iloc[-1]
        vwap = df["VWAP"].iloc[-1]

        if price > vwap:
            return "above_vwap", 1
        elif price < vwap:
            return "below_vwap", -1
        else:
            return "at_vwap", 0


    # -------------------------------------------------
    # MASTER MOMENTUM ANALYSIS
    # -------------------------------------------------
    def analyze_momentum(self, df):

        rsi_label, rsi_score = self.rsi_signal(df)
        macd_label, macd_score = self.macd_signal(df)
        stoch_label, stoch_score = self.stochastic_signal(df)
        volume_label, volume_score = self.volume_confirmation(df)
        vwap_label, vwap_score = self.vwap_position(df)

        total_score = (
            rsi_score +
            macd_score +
            stoch_score +
            volume_score +
            vwap_score
        )

        if total_score > 0:
            bias = "Bullish Momentum"
        elif total_score < 0:
            bias = "Bearish Momentum"
        else:
            bias = "Neutral Momentum"

        return {
            "rsi": rsi_label,
            "macd": macd_label,
            "stochastic": stoch_label,
            "volume": volume_label,
            "vwap": vwap_label,
            "momentum_bias": bias,
            "momentum_score": total_score
        }
