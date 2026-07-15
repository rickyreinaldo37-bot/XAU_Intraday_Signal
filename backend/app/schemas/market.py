from __future__ import annotations

from pydantic import BaseModel


class Candle(BaseModel):
    ts: int  # unix seconds (UTC, bar open time)
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0


class PriceQuote(BaseModel):
    price: float
    change: float | None = None
    change_percent: float | None = None
    ts: int
    symbol: str
    source: str


class CandleSeries(BaseModel):
    timeframe: str
    symbol: str
    source: str
    candles: list[Candle]
