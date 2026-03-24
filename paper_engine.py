from datetime import datetime


class PaperAccount:
    def __init__(self, capital=100000):
        self.initial_capital = capital
        self.capital = capital
        self.equity = capital
        self.peak_equity = capital
        self.daily_pnl = 0
        self.open_positions = []
        self.closed_trades = []

    def update_equity(self, pnl):
        self.equity += pnl
        self.daily_pnl += pnl
        if self.equity > self.peak_equity:
            self.peak_equity = self.equity


class PaperTrade:
    def __init__(self, stock, direction, entry, stop, target, qty):
        self.stock = stock
        self.direction = direction
        self.entry = entry
        self.stop = stop
        self.target = target
        self.qty = qty
        self.status = "OPEN"
        self.open_time = datetime.utcnow()
        self.close_time = None
        self.pnl = 0
        self.exit_reason = None

    def check_exit(self, current_price):
        if self.direction == "BUY":
            if current_price <= self.stop:
                self.status = "CLOSED"
                self.pnl = (self.stop - self.entry) * self.qty
                self.exit_reason = "STOP"
            elif current_price >= self.target:
                self.status = "CLOSED"
                self.pnl = (self.target - self.entry) * self.qty
                self.exit_reason = "TARGET"

        elif self.direction == "SELL":
            if current_price >= self.stop:
                self.status = "CLOSED"
                self.pnl = (self.entry - self.stop) * self.qty
                self.exit_reason = "STOP"
            elif current_price <= self.target:
                self.status = "CLOSED"
                self.pnl = (self.entry - self.target) * self.qty
                self.exit_reason = "TARGET"

        if self.status == "CLOSED":
            self.close_time = datetime.utcnow()


def open_trade(account, stock, direction, entry, stop, target, qty):

    trade = PaperTrade(stock, direction, entry, stop, target, qty)
    account.open_positions.append(trade)
    return trade


def update_trades(account, stock, current_price):

    for trade in account.open_positions:
        if trade.stock == stock and trade.status == "OPEN":
            trade.check_exit(current_price)

    closed = [t for t in account.open_positions if t.status == "CLOSED"]

    for trade in closed:
        account.update_equity(trade.pnl)
        account.closed_trades.append(trade)

    account.open_positions = [
        t for t in account.open_positions if t.status == "OPEN"
    ]
