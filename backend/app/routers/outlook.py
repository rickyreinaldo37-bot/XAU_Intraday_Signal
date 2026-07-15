from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request

from app.schemas.outlook import DailyOutlook, OutlookStatus, OutlookSummary
from app.services.outlook import OutlookService

router = APIRouter(prefix="/api/outlook", tags=["outlook"])


def get_outlook_service(request: Request) -> OutlookService:
    return request.app.state.outlook_service


@router.get("/latest", response_model=DailyOutlook | None)
async def latest_outlook(
    service: OutlookService = Depends(get_outlook_service),
) -> DailyOutlook | None:
    return await service.latest()


@router.get("/history", response_model=list[OutlookSummary])
async def outlook_history(
    limit: int = Query(30, ge=1, le=200),
    service: OutlookService = Depends(get_outlook_service),
) -> list[OutlookSummary]:
    return await service.history(limit)


@router.get("/status", response_model=OutlookStatus)
async def outlook_status(request: Request) -> OutlookStatus:
    settings = request.app.state.settings
    scheduler = getattr(request.app.state, "outlook_scheduler", None)
    service: OutlookService = request.app.state.outlook_service
    return OutlookStatus(
        scheduler_enabled=scheduler is not None,
        next_run_utc=scheduler.next_run.isoformat(timespec="minutes") if scheduler else None,
        hour_utc=settings.outlook_hour_utc,
        minute_utc=settings.outlook_minute_utc,
        weekdays_only=settings.outlook_weekdays_only,
        channels=[c.name for c in service.channels],
        last_outlook_date=await service.last_generated_date(),
    )


@router.get("/{outlook_id}", response_model=DailyOutlook)
async def get_outlook(
    outlook_id: int,
    service: OutlookService = Depends(get_outlook_service),
) -> DailyOutlook:
    outlook = await service.get(outlook_id)
    if outlook is None:
        raise HTTPException(status_code=404, detail="outlook not found")
    return outlook


@router.post("/generate", response_model=DailyOutlook)
async def generate_outlook(
    deliver: bool = Body(default=False, embed=True),
    service: OutlookService = Depends(get_outlook_service),
) -> DailyOutlook:
    """Generate a fresh outlook now (on-demand). Delivery is opt-in here so a
    UI preview never spams client channels by accident."""
    return await service.generate(trigger="manual", deliver=deliver)
