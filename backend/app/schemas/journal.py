from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class JournalEntryCreate(BaseModel):
    direction: Literal["long", "short"]
    entry: float
    exit: float | None = None
    stop_loss: float | None = None
    size_lots: float | None = None
    opened_at: str | None = None
    closed_at: str | None = None
    setup: str = ""
    tags: str = ""
    notes: str = ""
    signal_bias: str | None = None
    signal_confidence: float | None = None


class JournalEntryUpdate(BaseModel):
    direction: Literal["long", "short"] | None = None
    entry: float | None = None
    exit: float | None = None
    stop_loss: float | None = None
    size_lots: float | None = None
    opened_at: str | None = None
    closed_at: str | None = None
    setup: str | None = None
    tags: str | None = None
    notes: str | None = None


class JournalEntryOut(BaseModel):
    id: int
    created_at: str
    opened_at: str
    closed_at: str | None = None
    direction: str
    entry: float
    exit: float | None = None
    stop_loss: float | None = None
    size_lots: float | None = None
    pnl: float | None = None
    r_multiple: float | None = None
    setup: str = ""
    tags: str = ""
    notes: str = ""
    signal_bias: str | None = None
    signal_confidence: float | None = None


class JournalStats(BaseModel):
    total_trades: int
    closed_trades: int
    wins: int
    losses: int
    win_rate: float | None = None
    total_pnl: float
    avg_r: float | None = None
    expectancy_r: float | None = None
    profit_factor: float | None = None
    max_drawdown_r: float | None = None
    equity_curve_r: list[float] = []  # cumulative R over closed trades
