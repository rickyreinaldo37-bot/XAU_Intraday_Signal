"""Database models: trade plans, journal entries, user settings, signal history."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class TradePlan(Base):
    __tablename__ = "trade_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[str] = mapped_column(String(40), default=utcnow_iso)
    direction: Mapped[str] = mapped_column(String(8))  # long | short
    status: Mapped[str] = mapped_column(String(16), default="planned")  # planned|active|done|cancelled
    entry: Mapped[float] = mapped_column(Float)
    stop_loss: Mapped[float] = mapped_column(Float)
    take_profit_1: Mapped[float] = mapped_column(Float)
    take_profit_2: Mapped[float | None] = mapped_column(Float, nullable=True)
    size_lots: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    rr_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    rationale: Mapped[str] = mapped_column(Text, default="")
    signal_bias: Mapped[str | None] = mapped_column(String(12), nullable=True)
    signal_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)


class JournalEntry(Base):
    __tablename__ = "journal_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[str] = mapped_column(String(40), default=utcnow_iso)
    opened_at: Mapped[str] = mapped_column(String(40), default=utcnow_iso)
    closed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    direction: Mapped[str] = mapped_column(String(8))  # long | short
    entry: Mapped[float] = mapped_column(Float)
    exit: Mapped[float | None] = mapped_column(Float, nullable=True)
    stop_loss: Mapped[float | None] = mapped_column(Float, nullable=True)
    size_lots: Mapped[float | None] = mapped_column(Float, nullable=True)
    pnl: Mapped[float | None] = mapped_column(Float, nullable=True)
    r_multiple: Mapped[float | None] = mapped_column(Float, nullable=True)
    setup: Mapped[str] = mapped_column(String(64), default="")
    tags: Mapped[str] = mapped_column(String(256), default="")  # comma separated
    notes: Mapped[str] = mapped_column(Text, default="")
    signal_bias: Mapped[str | None] = mapped_column(String(12), nullable=True)
    signal_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)


class AppSettings(Base):
    """Single-row table (id=1) with runtime-editable preferences."""

    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    weight_technical: Mapped[float] = mapped_column(Float, default=0.40)
    weight_fed: Mapped[float] = mapped_column(Float, default=0.20)
    weight_macro: Mapped[float] = mapped_column(Float, default=0.20)
    weight_news: Mapped[float] = mapped_column(Float, default=0.20)
    confidence_threshold: Mapped[float] = mapped_column(Float, default=55.0)
    account_size: Mapped[float] = mapped_column(Float, default=10_000.0)
    risk_percent: Mapped[float] = mapped_column(Float, default=1.0)
    default_timeframe: Mapped[str] = mapped_column(String(8), default="15m")


class SignalSnapshot(Base):
    """History of computed signals, for the dashboard trend line and audit."""

    __tablename__ = "signal_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[str] = mapped_column(String(40), default=utcnow_iso, index=True)
    bias: Mapped[str] = mapped_column(String(12))
    confidence: Mapped[float] = mapped_column(Float)
    overall_score: Mapped[float] = mapped_column(Float)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    pillars_json: Mapped[str] = mapped_column(Text, default="{}")


class DailyOutlookRow(Base):
    """Archive of generated daily outlook reports (one or more per day)."""

    __tablename__ = "daily_outlooks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[str] = mapped_column(String(16), index=True)
    generated_at: Mapped[str] = mapped_column(String(40), default=utcnow_iso)
    title: Mapped[str] = mapped_column(String(200), default="")
    writer_source: Mapped[str] = mapped_column(String(12), default="template")
    trigger: Mapped[str] = mapped_column(String(16), default="manual")
    markdown: Mapped[str] = mapped_column(Text, default="")
    evidence_json: Mapped[str] = mapped_column(Text, default="{}")
    deliveries_json: Mapped[str] = mapped_column(Text, default="[]")
