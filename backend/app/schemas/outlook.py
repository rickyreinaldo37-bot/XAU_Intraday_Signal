"""Schemas for the daily XAU market-outlook agent.

The evidence pack is assembled deterministically from live data sources; the
LLM only turns it into prose. Everything the report claims must exist here.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app.schemas.calendar import EconomicEvent
from app.schemas.fedwatch import FedWatchOutlook
from app.schemas.signal import SignalResult

AssetUnit = Literal["usd", "index", "pct_yield"]


class DailySeries(BaseModel):
    """Daily OHLC history for one symbol (oldest -> newest)."""

    symbol: str
    label: str = ""
    unit: AssetUnit = "usd"
    ts: list[int] = []
    opens: list[float] = []
    highs: list[float] = []
    lows: list[float] = []
    closes: list[float] = []


class AssetSnapshot(BaseModel):
    symbol: str
    label: str
    unit: AssetUnit = "usd"
    last: float
    change_1d: float | None = None  # absolute (pp for yields)
    change_5d: float | None = None
    change_1m: float | None = None
    change_1d_pct: float | None = None
    change_5d_pct: float | None = None
    change_1m_pct: float | None = None
    as_of_ts: int


class DerivedStats(BaseModel):
    gold_silver_ratio: float | None = None
    gold_realized_vol_20d: float | None = None  # annualised, percent
    gold_move_zscore_1d: float | None = None  # yesterday's move vs 60d history
    corr_gold_dxy_20d: float | None = None
    corr_gold_us10y_20d: float | None = None
    gold_atr_14d: float | None = None
    gold_52w_high: float | None = None
    gold_52w_low: float | None = None


class CrossAssetSnapshot(BaseModel):
    assets: list[AssetSnapshot] = []
    derived: DerivedStats = DerivedStats()
    source: str = ""


class MacroIndicator(BaseModel):
    series_id: str
    label: str
    value: float
    as_of: str  # ISO date of the observation
    change_1w: float | None = None  # percentage points
    change_1m: float | None = None
    unit: str = "%"


class MacroIndicators(BaseModel):
    indicators: list[MacroIndicator] = []
    source: str = ""


class CotReport(BaseModel):
    report_date: str
    managed_money_long: int
    managed_money_short: int
    managed_money_net: int
    net_change_1w: int | None = None
    open_interest: int | None = None
    source: str = "cftc"


class EtfHoldings(BaseModel):
    as_of: str
    tonnes: float
    change_1d_tonnes: float | None = None
    change_1w_tonnes: float | None = None
    fund: str = "GLD"
    source: str = ""


class PositioningSnapshot(BaseModel):
    cot: CotReport | None = None
    etf: EtfHoldings | None = None


class KeyLevel(BaseModel):
    price: float
    kind: Literal["support", "resistance"]
    timeframe: str
    strength: float
    touches: int


class TechnicalBrief(BaseModel):
    timeframe: str
    last_price: float
    trend_direction: str
    trend_strength: float
    structure: str
    rsi: float | None = None
    macd_hist: float | None = None
    atr: float | None = None
    ema_fast: float | None = None
    ema_slow: float | None = None
    last_structure_event: str | None = None
    notes: list[str] = []


class Scenario(BaseModel):
    name: Literal["Base", "Bull", "Bear"]
    probability: float  # 0..1
    price_low: float
    price_high: float
    drivers: list[str] = []
    invalidation: str | None = None


class NewsTheme(BaseModel):
    keyword: str
    count: int
    weight: float


class NewsBrief(BaseModel):
    risk_index: float
    themes: list[NewsTheme] = []
    top_headlines: list[str] = []
    source: str = ""


class OutlookEvidence(BaseModel):
    as_of_ts: int
    as_of_date: str  # ISO date (UTC) the outlook is for
    spot: AssetSnapshot | None = None
    cross_asset: CrossAssetSnapshot = CrossAssetSnapshot()
    macro: MacroIndicators = MacroIndicators()
    fedwatch: FedWatchOutlook | None = None
    recent_events: list[EconomicEvent] = []
    upcoming_events: list[EconomicEvent] = []
    news: NewsBrief = NewsBrief(risk_index=0.0)
    positioning: PositioningSnapshot = PositioningSnapshot()
    technicals: list[TechnicalBrief] = []
    key_levels: list[KeyLevel] = []
    scenarios: list[Scenario] = []
    signal: SignalResult | None = None
    warnings: list[str] = []
    data_sources: dict[str, str] = {}


class DeliveryResult(BaseModel):
    channel: str
    ok: bool
    detail: str = ""


class DailyOutlook(BaseModel):
    id: int | None = None
    date: str  # ISO date (UTC)
    generated_at: str  # ISO timestamp
    title: str
    markdown: str
    writer_source: Literal["llm", "template"]
    trigger: str = "manual"  # manual | scheduled | cli
    evidence: OutlookEvidence | None = None
    deliveries: list[DeliveryResult] = []


class OutlookSummary(BaseModel):
    id: int
    date: str
    generated_at: str
    title: str
    writer_source: str
    trigger: str


class OutlookStatus(BaseModel):
    scheduler_enabled: bool
    next_run_utc: str | None = None
    hour_utc: int
    minute_utc: int
    weekdays_only: bool
    channels: list[str] = []
    last_outlook_date: str | None = None
