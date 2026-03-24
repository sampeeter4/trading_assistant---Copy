class RiskEngine:
    def __init__(self, risk_percent=2):
        self.risk_percent = risk_percent

    def calculate_trade(self, price, atr, capital):
        risk_amount = capital * (self.risk_percent / 100)

        stop_loss = price - atr
        target = price + (2 * atr)

        risk_per_share = price - stop_loss
        if risk_per_share <= 0:
            return None

        quantity = int(risk_amount / risk_per_share)
        rr_ratio = (target - price) / (price - stop_loss)

        return {
            "entry": round(price, 2),
            "stop_loss": round(stop_loss, 2),
            "target": round(target, 2),
            "position_size": quantity,
            "rr_ratio": round(rr_ratio, 2),
        }
