from strategy_engine import StrategyEngine


class DecisionEngine:
    def __init__(self):
        self.engine = StrategyEngine()

    def analyze(
        self,
        market_context,
        structure_context,
        advanced_structure_context,
        momentum_context,
        level_context,
        candle_context,
        breakout_context,
    ):
        result = self.engine.run(None)
        return {
            "probability": 0,
            "decision": result["decision"],
            "confidence": result["confidence"],
            "scores": {},
            "entry": result["entry"],
            "stop_loss": result["stop_loss"],
            "target": result["target"],
        }
