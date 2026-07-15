from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from app.db.models import AppSettings
from app.routers.deps import get_db, get_signal_service
from app.schemas.settings import ProviderInfo, UserSettings
from app.services.signal import SignalService

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=UserSettings)
async def get_settings_route(service: SignalService = Depends(get_signal_service)) -> UserSettings:
    row = await service.get_user_settings()
    return _to_schema(row)


@router.put("", response_model=UserSettings)
async def update_settings(
    payload: UserSettings,
    db=Depends(get_db),
    service: SignalService = Depends(get_signal_service),
) -> UserSettings:
    async with db.session_factory() as session:
        row = await session.get(AppSettings, 1)
        if row is None:
            row = AppSettings(id=1)
            session.add(row)
        for field, value in payload.model_dump().items():
            setattr(row, field, value)
        await session.commit()
    # Invalidate the cached signal so new weights apply immediately.
    await service.cache.set_json("signal", None, 1)
    return payload


@router.get("/providers", response_model=ProviderInfo)
async def provider_info(request: Request) -> ProviderInfo:
    settings = request.app.state.settings
    market = request.app.state.market_service
    return ProviderInfo(
        price_provider=market.provider_name,
        calendar_provider=settings.calendar_provider,
        fedwatch_provider=settings.fedwatch_provider,
        news_provider=settings.news_provider,
        llm_provider=settings.llm_provider,
        llm_configured=bool(settings.anthropic_api_key) and settings.llm_provider == "anthropic",
        symbol=settings.yahoo_symbol if settings.price_provider == "yahoo" else settings.twelvedata_symbol,
    )


def _to_schema(row: AppSettings) -> UserSettings:
    return UserSettings(
        weight_technical=row.weight_technical,
        weight_fed=row.weight_fed,
        weight_macro=row.weight_macro,
        weight_news=row.weight_news,
        confidence_threshold=row.confidence_threshold,
        account_size=row.account_size,
        risk_percent=row.risk_percent,
        default_timeframe=row.default_timeframe,
    )
