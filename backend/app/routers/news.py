from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.routers.deps import get_signal_service
from app.schemas.news import NewsResponse
from app.services.signal import SignalService

router = APIRouter(prefix="/api/news", tags=["news"])


@router.get("", response_model=NewsResponse)
async def get_news(
    limit: int = Query(30, ge=1, le=100),
    service: SignalService = Depends(get_signal_service),
) -> NewsResponse:
    return await service.get_news(limit)
