class StrategyEngine:
    def run(self, data):
        return {
            "decision": "NO STRATEGY ACTIVE",
            "confidence": 0,
            "entry": None,
            "stop_loss": None,
            "target": None,
        }
