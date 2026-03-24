from datetime import datetime

from sqlalchemy import Column, DateTime, Float, Integer, String

from database import Base


class Trade(Base):
    __tablename__ = "trades"

    id = Column(Integer, primary_key=True, index=True)
    stock = Column(String)
    decision = Column(String)
    price = Column(Float)
    stop_loss = Column(Float)
    target = Column(Float)
    position_size = Column(Integer)
    confidence = Column(Float)
    timestamp = Column(DateTime, default=datetime.utcnow)


class BacktestResult(Base):
    __tablename__ = "backtests"

    id = Column(Integer, primary_key=True, index=True)
    stock = Column(String)
    net_return = Column(Float)
    win_rate = Column(Float)
    profit_factor = Column(Float)
    max_drawdown = Column(Float)
    timestamp = Column(DateTime, default=datetime.utcnow)


class ScannerSignal(Base):
    """Persisted snapshot of a scanner signal for later analytics.

    Stores both long and short signals produced by /scan-market.
    """

    __tablename__ = "scanner_signals"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String, index=True)
    signal = Column(String)  # BUY / SELL
    mode = Column(String)  # strict / relaxed
    timeframe = Column(String)
    entry = Column(Float)
    stop_loss = Column(Float)
    target1 = Column(Float)
    target2 = Column(Float)
    risk_reward = Column(Float)
    score = Column(Float)
    volume_ratio = Column(Float)
    rsi = Column(Float)
    market_trend = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

