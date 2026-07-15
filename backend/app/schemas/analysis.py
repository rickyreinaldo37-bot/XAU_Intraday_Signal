from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

SwingKind = Literal["high", "low"]
Direction = Literal["bullish", "bearish"]


class SwingPoint(BaseModel):
    index: int
    ts: int
    price: float
    kind: SwingKind


class TrendAssessment(BaseModel):
    direction: Literal["up", "down", "sideways"]
    strength: float  # 0..1
    structure: str  # e.g. "HH/HL"
    ema_fast: float | None = None
    ema_slow: float | None = None
    evidence: list[str] = []


class Level(BaseModel):
    price: float
    kind: Literal["support", "resistance"]
    touches: int
    strength: float  # 0..1
    last_touch_ts: int


class StructureEvent(BaseModel):
    kind: Literal["BOS", "CHoCH"]
    direction: Direction
    index: int
    ts: int
    price: float  # the swing level that was broken


class OrderBlock(BaseModel):
    kind: Direction
    index: int
    ts: int
    top: float
    bottom: float
    strength: float  # 0..1 (impulse displacement in ATRs, normalised)
    mitigated: bool = False  # price has traded back into the zone
    invalidated: bool = False  # price closed through the far side


class FairValueGap(BaseModel):
    kind: Direction
    index: int  # middle candle of the 3-bar pattern
    ts: int
    top: float
    bottom: float
    filled: bool = False


class IndicatorSnapshot(BaseModel):
    rsi: float | None = None
    macd: float | None = None
    macd_signal: float | None = None
    macd_hist: float | None = None
    atr: float | None = None
    ema_fast: float | None = None
    ema_slow: float | None = None


class TechnicalSummary(BaseModel):
    timeframe: str
    as_of_ts: int
    last_price: float
    trend: TrendAssessment
    levels: list[Level]
    structure_events: list[StructureEvent]
    order_blocks: list[OrderBlock]
    fvgs: list[FairValueGap]
    swings: list[SwingPoint]
    indicators: IndicatorSnapshot
