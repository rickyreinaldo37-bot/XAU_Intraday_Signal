from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class PlanSuggestion(BaseModel):
    stance: Literal["long", "short", "stand_aside"]
    entry: float | None = None
    stop_loss: float | None = None
    take_profit_1: float | None = None
    take_profit_2: float | None = None
    rr_ratio: float | None = None
    size_lots: float | None = None
    risk_amount: float | None = None
    rationale: list[str] = []
    bias: str
    confidence: float


class TradePlanCreate(BaseModel):
    direction: Literal["long", "short"]
    entry: float
    stop_loss: float
    take_profit_1: float
    take_profit_2: float | None = None
    size_lots: float | None = None
    risk_amount: float | None = None
    rationale: str = ""
    signal_bias: str | None = None
    signal_confidence: float | None = None


class TradePlanOut(TradePlanCreate):
    id: int
    created_at: str
    status: str
    rr_ratio: float | None = None


class TradePlanUpdate(BaseModel):
    status: Literal["planned", "active", "done", "cancelled"] | None = None
