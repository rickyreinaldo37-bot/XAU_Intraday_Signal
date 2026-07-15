from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.db.models import TradePlan
from app.routers.deps import get_db, get_signal_service
from app.schemas.planner import PlanSuggestion, TradePlanCreate, TradePlanOut, TradePlanUpdate
from app.services.planner import suggest_plan
from app.services.signal import SignalService

router = APIRouter(prefix="/api/plans", tags=["planner"])


@router.get("/suggest", response_model=PlanSuggestion)
async def get_suggestion(service: SignalService = Depends(get_signal_service)) -> PlanSuggestion:
    signal = await service.compute_signal()
    technical = await service.get_technical()
    user_settings = await service.get_user_settings()
    return suggest_plan(
        signal,
        technical,
        account_size=user_settings.account_size,
        risk_percent=user_settings.risk_percent,
        confidence_threshold=user_settings.confidence_threshold,
    )


@router.get("", response_model=list[TradePlanOut])
async def list_plans(db=Depends(get_db)) -> list[TradePlanOut]:
    async with db.session_factory() as session:
        rows = (await session.execute(select(TradePlan).order_by(TradePlan.id.desc()))).scalars().all()
    return [_to_out(r) for r in rows]


@router.post("", response_model=TradePlanOut, status_code=201)
async def create_plan(payload: TradePlanCreate, db=Depends(get_db)) -> TradePlanOut:
    risk = abs(payload.entry - payload.stop_loss)
    rr = round(abs(payload.take_profit_1 - payload.entry) / risk, 2) if risk > 0 else None
    row = TradePlan(**payload.model_dump(), rr_ratio=rr)
    async with db.session_factory() as session:
        session.add(row)
        await session.commit()
        await session.refresh(row)
    return _to_out(row)


@router.patch("/{plan_id}", response_model=TradePlanOut)
async def update_plan(plan_id: int, payload: TradePlanUpdate, db=Depends(get_db)) -> TradePlanOut:
    async with db.session_factory() as session:
        row = await session.get(TradePlan, plan_id)
        if row is None:
            raise HTTPException(status_code=404, detail="plan not found")
        if payload.status is not None:
            row.status = payload.status
        await session.commit()
        await session.refresh(row)
    return _to_out(row)


@router.delete("/{plan_id}", status_code=204)
async def delete_plan(plan_id: int, db=Depends(get_db)) -> None:
    async with db.session_factory() as session:
        row = await session.get(TradePlan, plan_id)
        if row is None:
            raise HTTPException(status_code=404, detail="plan not found")
        await session.delete(row)
        await session.commit()


def _to_out(row: TradePlan) -> TradePlanOut:
    return TradePlanOut(
        id=row.id,
        created_at=row.created_at,
        status=row.status,
        direction=row.direction,
        entry=row.entry,
        stop_loss=row.stop_loss,
        take_profit_1=row.take_profit_1,
        take_profit_2=row.take_profit_2,
        size_lots=row.size_lots,
        risk_amount=row.risk_amount,
        rr_ratio=row.rr_ratio,
        rationale=row.rationale,
        signal_bias=row.signal_bias,
        signal_confidence=row.signal_confidence,
    )
