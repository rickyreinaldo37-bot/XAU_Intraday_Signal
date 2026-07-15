from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.routers.deps import get_signal_service
from app.schemas.signal import SignalHistoryPoint, SignalResult
from app.services.signal import SignalService

router = APIRouter(prefix="/api/signal", tags=["signal"])


@router.get("", response_model=SignalResult)
async def get_signal(
    refresh: bool = Query(False),
    service: SignalService = Depends(get_signal_service),
) -> SignalResult:
    return await service.compute_signal(force_refresh=refresh)


@router.get("/history", response_model=list[SignalHistoryPoint])
async def get_signal_history(
    limit: int = Query(200, ge=1, le=1000),
    service: SignalService = Depends(get_signal_service),
) -> list[SignalHistoryPoint]:
    return await service.signal_history(limit)
