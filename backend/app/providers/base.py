"""Provider interfaces. Every external data source implements one of these,
so any of them can be swapped via environment variables without touching the
analytics or UI layers (PRD: 'design every module to allow swapping data
providers')."""
from __future__ import annotations

from abc import ABC, abstractmethod

from app.schemas.calendar import EconomicEvent
from app.schemas.fedwatch import FedWatchOutlook
from app.schemas.market import Candle, PriceQuote
from app.schemas.news import NewsItem
from app.schemas.outlook import DailySeries, MacroIndicators, PositioningSnapshot


class PriceProvider(ABC):
    name: str = "base"

    @abstractmethod
    async def get_quote(self) -> PriceQuote: ...

    @abstractmethod
    async def get_candles(self, timeframe: str, limit: int = 400) -> list[Candle]: ...


class CalendarProvider(ABC):
    name: str = "base"

    @abstractmethod
    async def get_events(self, hours_back: int, hours_forward: int) -> list[EconomicEvent]: ...


class FedWatchProvider(ABC):
    name: str = "base"

    @abstractmethod
    async def get_outlook(self) -> FedWatchOutlook | None: ...


class NewsProvider(ABC):
    name: str = "base"

    @abstractmethod
    async def get_headlines(self, limit: int = 40) -> list[NewsItem]: ...


class MacroMarketProvider(ABC):
    """Cross-asset daily closes + macro series for the daily outlook."""

    name: str = "base"

    @abstractmethod
    async def get_daily_closes(self, lookback_days: int = 260) -> dict[str, DailySeries]:
        """Map of symbol -> daily OHLC series (oldest -> newest)."""

    @abstractmethod
    async def get_macro_indicators(self) -> MacroIndicators: ...


class PositioningProvider(ABC):
    name: str = "base"

    @abstractmethod
    async def get_positioning(self) -> PositioningSnapshot: ...


class ProviderError(RuntimeError):
    pass
