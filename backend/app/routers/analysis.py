from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.routers.deps import get_signal_service
from app.schemas.analysis import TechnicalSummary
from app.services.signal import SignalService

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


@router.get("/technical", response_model=TechnicalSummary)
async def get_technical(
    timeframe: str = Query(None),
    service: SignalService = Depends(get_signal_service),
) -> TechnicalSummary:
    try:
        return await service.get_technical(timeframe)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"analysis unavailable: {exc}") from exc
