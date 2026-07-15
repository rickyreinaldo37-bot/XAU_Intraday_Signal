from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.routers.deps import get_signal_service
from app.schemas.calendar import CalendarResponse
from app.services.signal import SignalService

router = APIRouter(prefix="/api/calendar", tags=["calendar"])


@router.get("", response_model=CalendarResponse)
async def get_calendar(
    hours_back: int = Query(48, ge=1, le=168),
    hours_forward: int = Query(48, ge=1, le=168),
    service: SignalService = Depends(get_signal_service),
) -> CalendarResponse:
    events, source = await service.get_calendar_events(hours_back, hours_forward)
    return CalendarResponse(
        events=events,
        source=source,
        window_hours_back=hours_back,
        window_hours_forward=hours_forward,
    )
