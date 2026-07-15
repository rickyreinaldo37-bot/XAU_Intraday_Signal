"""Market data access with caching."""
from __future__ import annotations

from app.core.cache import Cache
from app.providers.base import PriceProvider
from app.schemas.market import Candle, CandleSeries, PriceQuote

_QUOTE_TTL = 5
_CANDLE_TTL = {"1m": 30, "5m": 60, "15m": 90, "30m": 120, "1h": 180, "4h": 300, "1d": 600}


class MarketService:
    def __init__(self, provider: PriceProvider, cache: Cache) -> None:
        self._provider = provider
        self._cache = cache

    @property
    def provider_name(self) -> str:
        return self._provider.name

    async def get_quote(self) -> PriceQuote:
        cached = await self._cache.get_json("quote")
        if cached:
            return PriceQuote(**cached)
        quote = await self._provider.get_quote()
        await self._cache.set_json("quote", quote.model_dump(), _QUOTE_TTL)
        return quote

    async def get_candles(self, timeframe: str, limit: int = 400) -> CandleSeries:
        key = f"candles:{timeframe}:{limit}"
        cached = await self._cache.get_json(key)
        if cached:
            return CandleSeries(**cached)
        candles = await self._provider.get_candles(timeframe, limit)
        series = CandleSeries(
            timeframe=timeframe,
            symbol=getattr(self._provider, "_symbol", "XAUUSD"),
            source=self._provider.name,
            candles=candles,
        )
        await self._cache.set_json(key, series.model_dump(), _CANDLE_TTL.get(timeframe, 120))
        return series

    async def get_candle_models(self, timeframe: str, limit: int = 400) -> list[Candle]:
        return (await self.get_candles(timeframe, limit)).candles
