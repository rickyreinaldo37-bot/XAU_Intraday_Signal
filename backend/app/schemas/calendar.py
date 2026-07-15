from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

Impact = Literal["high", "medium", "low", "none"]


class EconomicEvent(BaseModel):
    title: str
    country: str  # currency code, e.g. USD
    ts: int  # unix seconds (UTC)
    impact: Impact = "none"
    actual: str | None = None
    forecast: str | None = None
    previous: str | None = None
    source: str = ""


class CalendarResponse(BaseModel):
    events: list[EconomicEvent]
    source: str
    window_hours_back: int
    window_hours_forward: int
