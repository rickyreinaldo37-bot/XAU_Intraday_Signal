"""Signal orchestration: gather all inputs, score pillars, fuse, narrate."""
from __future__ import annotations

import asyncio
import json
import logging
import time

from sqlalchemy import delete, select

from app.ai.narrator import Narrator
from app.analysis.engine import analyze
from app.core.cache import Cache
from app.core.config import Settings
from app.db.base import Database
from app.db.models import AppSettings, SignalSnapshot
from app.providers.base import CalendarProvider, FedWatchProvider, NewsProvider
from app.schemas.analysis import TechnicalSummary
from app.schemas.calendar import EconomicEvent
from app.schemas.fedwatch import FedWatchOutlook
from app.schemas.news import NewsItem, NewsResponse
from app.schemas.signal import SignalHistoryPoint, SignalResult
from app.scoring.fed import score_fed
from app.scoring.fusion import fuse
from app.scoring.macro import score_macro, upcoming_high_impact
from app.scoring.news import annotate_items, risk_index, score_news
from app.scoring.technical import score_technical
from app.services.market import MarketService

logger = logging.getLogger(__name__)

_SIGNAL_TTL = 30
_CALENDAR_TTL = 600
_FEDWATCH_TTL = 600
_NEWS_TTL = 300
_STALE_PRICE_SECONDS = 30 * 60


class SignalService:
    def __init__(
        self,
        settings: Settings,
        cache: Cache,
        db: Database,
        market: MarketService,
        calendar: CalendarProvider,
        fedwatch: FedWatchProvider,
        news: NewsProvider,
        narrator: Narrator,
    ) -> None:
        self.settings = settings
        self.cache = cache
        self.db = db
        self.market = market
        self.calendar = calendar
        self.fedwatch = fedwatch
        self.news = news
        self.narrator = narrator

    # ---------- cached input fetchers ----------

    async def get_calendar_events(
        self, hours_back: int = 48, hours_forward: int = 48
    ) -> tuple[list[EconomicEvent], str]:
        key = f"calendar:{hours_back}:{hours_forward}"
        cached = await self.cache.get_json(key)
        if cached:
            return [EconomicEvent(**e) for e in cached["events"]], cached["source"]
        try:
            events = await self.calendar.get_events(hours_back, hours_forward)
            source = self.calendar.name
        except Exception as exc:  # noqa: BLE001
            logger.warning("calendar fetch failed: %s", exc)
            return [], "unavailable"
        events.sort(key=lambda e: e.ts)
        await self.cache.set_json(
            key,
            {"events": [e.model_dump() for e in events], "source": source},
            _CALENDAR_TTL,
        )
        return events, source

    async def get_fedwatch(self) -> FedWatchOutlook | None:
        cached = await self.cache.get_json("fedwatch")
        if cached:
            return FedWatchOutlook(**cached)
        outlook = await self.fedwatch.get_outlook()
        if outlook is not None:
            await self.cache.set_json("fedwatch", outlook.model_dump(), _FEDWATCH_TTL)
        return outlook

    async def get_news(self, limit: int | None = None) -> NewsResponse:
        limit = limit or self.settings.news_max_items
        key = f"news:{limit}"
        cached = await self.cache.get_json(key)
        if cached:
            return NewsResponse(**cached)
        try:
            items = await self.news.get_headlines(limit)
            source = self.news.name
        except Exception as exc:  # noqa: BLE001
            logger.warning("news fetch failed: %s", exc)
            items, source = [], "unavailable"
        annotated = annotate_items(items)
        response = NewsResponse(
            items=annotated,
            risk_index=round(risk_index(annotated, int(time.time())), 1),
            source=source,
        )
        await self.cache.set_json(key, response.model_dump(), _NEWS_TTL)
        return response

    async def get_technical(self, timeframe: str | None = None) -> TechnicalSummary:
        timeframe = timeframe or self.settings.primary_timeframe
        key = f"technical:{timeframe}"
        cached = await self.cache.get_json(key)
        if cached:
            return TechnicalSummary(**cached)
        candles = await self.market.get_candle_models(timeframe, 400)
        summary = analyze(candles, timeframe)
        await self.cache.set_json(key, summary.model_dump(), 60)
        return summary

    # ---------- runtime user settings ----------

    async def get_user_settings(self) -> AppSettings:
        async with self.db.session_factory() as session:
            row = await session.get(AppSettings, 1)
            if row is None:
                row = AppSettings(
                    id=1,
                    weight_technical=self.settings.weight_technical,
                    weight_fed=self.settings.weight_fed,
                    weight_macro=self.settings.weight_macro,
                    weight_news=self.settings.weight_news,
                    confidence_threshold=self.settings.confidence_threshold,
                )
                session.add(row)
                await session.commit()
            return row

    # ---------- the decision engine ----------

    async def compute_signal(self, force_refresh: bool = False) -> SignalResult:
        if not force_refresh:
            cached = await self.cache.get_json("signal")
            if cached:
                return SignalResult(**cached)

        now_ts = int(time.time())
        user_settings = await self.get_user_settings()

        technical_task = asyncio.create_task(self.get_technical())
        calendar_task = asyncio.create_task(self.get_calendar_events())
        fedwatch_task = asyncio.create_task(self._safe_fedwatch())
        news_task = asyncio.create_task(self.get_news())

        warnings: list[str] = []
        pillars = []
        price: float | None = None

        # Technical pillar (the price feed can fail independently).
        try:
            technical = await technical_task
            price = technical.last_price
            pillars.append(score_technical(technical))
            if now_ts - technical.as_of_ts > _STALE_PRICE_SECONDS:
                age_min = (now_ts - technical.as_of_ts) // 60
                warnings.append(
                    f"Price data is stale ({age_min} min old) - market may be closed"
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning("technical analysis failed: %s", exc)
            from app.schemas.signal import PillarScore

            pillars.append(
                PillarScore(
                    name="technical", score=0.0, weight=0.0, coverage=0.0,
                    evidence=[f"Technical data unavailable ({exc})"],
                )
            )

        events, _ = await calendar_task
        pillars.append(
            score_macro(events, now_ts, currencies=self.settings.calendar_currency_list)
        )
        imminent = upcoming_high_impact(
            events, now_ts, horizon_hours=2.0, currencies=self.settings.calendar_currency_list
        )
        for event in imminent[:2]:
            minutes = max(0, (event.ts - now_ts) // 60)
            warnings.append(
                f"High-impact event in {minutes} min: {event.title} - expect volatility"
            )

        outlook = await fedwatch_task
        pillars.append(score_fed(outlook))

        news_response = await news_task
        pillars.append(score_news(news_response.items, now_ts))

        weights = {
            "technical": user_settings.weight_technical,
            "fed": user_settings.weight_fed,
            "macro": user_settings.weight_macro,
            "news": user_settings.weight_news,
        }
        signal = fuse(pillars, weights, now_ts, warnings, price)

        narrative = await self.narrator.narrate(signal)
        signal = signal.model_copy(
            update={"narrative": narrative, "narrative_source": self.narrator.source}
        )

        await self.cache.set_json("signal", signal.model_dump(), _SIGNAL_TTL)
        await self._store_snapshot(signal)
        return signal

    async def _safe_fedwatch(self) -> FedWatchOutlook | None:
        try:
            return await self.get_fedwatch()
        except Exception as exc:  # noqa: BLE001
            logger.warning("fedwatch fetch failed: %s", exc)
            return None

    async def _store_snapshot(self, signal: SignalResult) -> None:
        try:
            async with self.db.session_factory() as session:
                session.add(
                    SignalSnapshot(
                        bias=signal.bias,
                        confidence=signal.confidence,
                        overall_score=signal.overall_score,
                        price=signal.price,
                        pillars_json=json.dumps(
                            {p.name: p.score for p in signal.pillars}
                        ),
                    )
                )
                # Keep the table bounded (single-user tool).
                ids = (
                    await session.execute(
                        select(SignalSnapshot.id).order_by(SignalSnapshot.id.desc()).offset(2000)
                    )
                ).scalars().all()
                if ids:
                    await session.execute(delete(SignalSnapshot).where(SignalSnapshot.id.in_(ids)))
                await session.commit()
        except Exception as exc:  # noqa: BLE001
            logger.warning("failed to store signal snapshot: %s", exc)

    async def signal_history(self, limit: int = 200) -> list[SignalHistoryPoint]:
        async with self.db.session_factory() as session:
            rows = (
                (
                    await session.execute(
                        select(SignalSnapshot).order_by(SignalSnapshot.id.desc()).limit(limit)
                    )
                )
                .scalars()
                .all()
            )
        return [
            SignalHistoryPoint(
                ts=r.ts, bias=r.bias, confidence=r.confidence,
                overall_score=r.overall_score, price=r.price,
            )
            for r in reversed(rows)
        ]
