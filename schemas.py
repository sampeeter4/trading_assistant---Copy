from typing import Optional, List
from datetime import datetime

from pydantic import BaseModel


class AnalyzeResponse(BaseModel):
    stock: str
    price: float
    market_regime: str
    score: int
    confidence_percent: float
    decision: str
    stop_loss: Optional[float]
    target: Optional[float]
    position_size: int


class TradeRecord(BaseModel):
    id: int
    stock: str
    decision: str
    price: float
    stop_loss: Optional[float]
    target: Optional[float]
    position_size: int
    confidence: float
    timestamp: datetime

    class Config:
        from_attributes = True


class TradesResponse(BaseModel):
    trades: List[TradeRecord]


class ScannerSignalRecord(BaseModel):
    id: int
    symbol: str
    signal: str
    mode: str
    timeframe: str
    entry: float
    stop_loss: float
    target1: float
    target2: float
    risk_reward: float
    score: float
    volume_ratio: float
    rsi: float
    market_trend: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class ScannerSignalsResponse(BaseModel):
    signals: List[ScannerSignalRecord]
