class MultiTimeframeEngine:

    def __init__(self):
        pass

    # Higher timeframe bias based on slow trend
    def higher_tf_bias(self, df_htf):

        latest = df_htf.iloc[-1]

        ema_col = "EMA200" if "EMA200" in df_htf.columns else None
        if ema_col is None:
            return 0

        if latest["Close"] > latest[ema_col]:
            return 1   # bullish bias
        elif latest["Close"] < latest[ema_col]:
            return -1  # bearish bias
        else:
            return 0

    # Entry timeframe trigger: structure + momentum alignment
    def entry_tf_signal(self, structure_signal: int, momentum_signal: int) -> int:

        if structure_signal > 0 and momentum_signal > 0:
            return 1
        elif structure_signal < 0 and momentum_signal < 0:
            return -1
        else:
            return 0

    # Final alignment logic mapped to -1/0/+1 for probability engine
    def alignment_score(self, htf_bias: int, ltf_signal: int) -> int:

        if htf_bias == ltf_signal and htf_bias != 0:
            return 1   # strong alignment boost

        if htf_bias != ltf_signal and ltf_signal != 0:
            return -1  # conflict penalty

        return 0
