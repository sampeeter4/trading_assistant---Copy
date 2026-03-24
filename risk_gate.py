class RiskGate:
    def __init__(self, max_daily_loss=0.03, max_open_positions=3):
        self.max_daily_loss = max_daily_loss
        self.max_open_positions = max_open_positions

    def validate_trade(self, account, trade_risk_amount):
        # Check daily loss
        if account.daily_pnl <= -account.initial_capital * self.max_daily_loss:
            return False, "Daily loss limit reached"

        # Check open position limit
        if len(account.open_positions) >= self.max_open_positions:
            return False, "Max open positions reached"

        # Check sufficient capital
        if trade_risk_amount > account.capital * 0.02:
            return False, "Risk per trade too high"

        return True, "Approved"


class KillSwitch:
    def __init__(self, max_drawdown=0.1):
        self.max_drawdown = max_drawdown

    def check(self, account):
        drawdown = (account.peak_equity - account.equity) / account.peak_equity
        if drawdown >= self.max_drawdown:
            return True
        return False
