from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.db.models import JournalEntry, utcnow_iso
from app.routers.deps import get_db
from app.schemas.journal import (
    JournalEntryCreate,
    JournalEntryOut,
    JournalEntryUpdate,
    JournalStats,
)
from app.services.journal_stats import compute_pnl_and_r, compute_stats

router = APIRouter(prefix="/api/journal", tags=["journal"])


@router.get("", response_model=list[JournalEntryOut])
async def list_entries(db=Depends(get_db)) -> list[JournalEntryOut]:
    async with db.session_factory() as session:
        rows = (
            (await session.execute(select(JournalEntry).order_by(JournalEntry.id.desc())))
            .scalars()
            .all()
        )
    return [_to_out(r) for r in rows]


@router.get("/stats", response_model=JournalStats)
async def journal_stats(db=Depends(get_db)) -> JournalStats:
    async with db.session_factory() as session:
        rows = (
            (await session.execute(select(JournalEntry).order_by(JournalEntry.id.asc())))
            .scalars()
            .all()
        )
    return compute_stats(rows)


@router.post("", response_model=JournalEntryOut, status_code=201)
async def create_entry(payload: JournalEntryCreate, db=Depends(get_db)) -> JournalEntryOut:
    data = payload.model_dump()
    data["opened_at"] = data.get("opened_at") or utcnow_iso()
    row = JournalEntry(**data)
    _refresh_derived(row)
    async with db.session_factory() as session:
        session.add(row)
        await session.commit()
        await session.refresh(row)
    return _to_out(row)


@router.patch("/{entry_id}", response_model=JournalEntryOut)
async def update_entry(entry_id: int, payload: JournalEntryUpdate, db=Depends(get_db)) -> JournalEntryOut:
    async with db.session_factory() as session:
        row = await session.get(JournalEntry, entry_id)
        if row is None:
            raise HTTPException(status_code=404, detail="journal entry not found")
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(row, field, value)
        if row.exit is not None and not row.closed_at:
            row.closed_at = utcnow_iso()
        _refresh_derived(row)
        await session.commit()
        await session.refresh(row)
    return _to_out(row)


@router.delete("/{entry_id}", status_code=204)
async def delete_entry(entry_id: int, db=Depends(get_db)) -> None:
    async with db.session_factory() as session:
        row = await session.get(JournalEntry, entry_id)
        if row is None:
            raise HTTPException(status_code=404, detail="journal entry not found")
        await session.delete(row)
        await session.commit()


def _refresh_derived(row: JournalEntry) -> None:
    pnl, r_multiple = compute_pnl_and_r(row)
    row.pnl = pnl
    row.r_multiple = r_multiple


def _to_out(row: JournalEntry) -> JournalEntryOut:
    return JournalEntryOut(
        id=row.id,
        created_at=row.created_at,
        opened_at=row.opened_at,
        closed_at=row.closed_at,
        direction=row.direction,
        entry=row.entry,
        exit=row.exit,
        stop_loss=row.stop_loss,
        size_lots=row.size_lots,
        pnl=row.pnl,
        r_multiple=row.r_multiple,
        setup=row.setup,
        tags=row.tags,
        notes=row.notes,
        signal_bias=row.signal_bias,
        signal_confidence=row.signal_confidence,
    )
