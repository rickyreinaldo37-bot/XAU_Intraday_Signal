"""Gold AI Terminal API - application factory and lifespan wiring."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.ai.narrator import build_narrator
from app.ai.research_writer import build_research_writer
from app.core.cache import Cache
from app.core.config import get_settings
from app.db.base import Database
from app.delivery.channels import build_channels
from app.providers.registry import Providers
from app.routers import analysis, calendar, fedwatch, journal, market, news, outlook, planner, settings as settings_router, signal
from app.services.market import MarketService
from app.services.outlook import OutlookService
from app.services.outlook_scheduler import OutlookScheduler
from app.services.signal import SignalService

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.settings = settings

    app.state.http = httpx.AsyncClient()
    app.state.cache = Cache(settings.cache_url)
    await app.state.cache.connect()

    app.state.db = Database(settings.database_url)
    await app.state.db.create_all()

    providers = Providers(settings, app.state.http)
    app.state.providers = providers
    app.state.market_service = MarketService(providers.price, app.state.cache)
    app.state.signal_service = SignalService(
        settings=settings,
        cache=app.state.cache,
        db=app.state.db,
        market=app.state.market_service,
        calendar=providers.calendar,
        fedwatch=providers.fedwatch,
        news=providers.news,
        narrator=build_narrator(
            settings.llm_provider,
            settings.anthropic_api_key,
            settings.anthropic_model,
            settings.llm_max_tokens,
        ),
    )
    app.state.outlook_service = OutlookService(
        settings=settings,
        db=app.state.db,
        signal_service=app.state.signal_service,
        macro_market=providers.macro_market,
        positioning=providers.positioning,
        writer=build_research_writer(
            settings.llm_provider,
            settings.anthropic_api_key,
            settings.anthropic_model,
            settings.outlook_max_tokens,
        ),
        channels=build_channels(settings, app.state.http),
    )
    app.state.outlook_scheduler = None
    if settings.outlook_enabled:
        scheduler = OutlookScheduler(
            app.state.outlook_service,
            hour_utc=settings.outlook_hour_utc,
            minute_utc=settings.outlook_minute_utc,
            weekdays_only=settings.outlook_weekdays_only,
        )
        scheduler.start()
        app.state.outlook_scheduler = scheduler
    try:
        yield
    finally:
        if app.state.outlook_scheduler is not None:
            await app.state.outlook_scheduler.stop()
        await app.state.http.aclose()
        await app.state.cache.close()
        await app.state.db.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Gold AI Terminal API",
        description=(
            "AI-powered intraday decision support for XAU/USD. "
            "Aggregates technicals, macro data, Fed expectations and news into "
            "an explainable bias. Not an automated trading system - it never "
            "executes trades."
        ),
        version="0.1.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health", tags=["health"])
    async def health() -> dict:
        return {"status": "ok", "app": "gold-ai-terminal"}

    app.include_router(market.router)
    app.include_router(analysis.router)
    app.include_router(calendar.router)
    app.include_router(fedwatch.router)
    app.include_router(news.router)
    app.include_router(signal.router)
    app.include_router(planner.router)
    app.include_router(journal.router)
    app.include_router(settings_router.router)
    app.include_router(outlook.router)
    return app


app = create_app()
