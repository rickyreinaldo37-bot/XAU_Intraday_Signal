from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.routers.deps import get_signal_service
from app.schemas.fedwatch import FedWatchOutlook
from app.services.signal import SignalService

router = APIRouter(prefix="/api/fedwatch", tags=["fedwatch"])


@router.get("", response_model=FedWatchOutlook)
async def get_fedwatch(service: SignalService = Depends(get_signal_service)) -> FedWatchOutlook:
    outlook = await service.get_fedwatch()
    if outlook is None:
        raise HTTPException(status_code=503, detail="rate probability data unavailable")
    return outlook
