"""In-app daily scheduler for the outlook agent.

A single asyncio task sleeps until the configured UTC publication time, then
generates and delivers the report. If a report for today already exists
(e.g. the process restarted after publication, or the CLI/CI already ran),
the run is skipped. For serverless/cron setups use `python -m app.outlook_cli`
instead and leave OUTLOOK_ENABLED=false.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from app.services.outlook import OutlookService

logger = logging.getLogger(__name__)


def next_run_at(
    now: datetime, hour_utc: int, minute_utc: int, weekdays_only: bool
) -> datetime:
    """First candidate publication time strictly after `now` (UTC)."""
    candidate = now.replace(hour=hour_utc, minute=minute_utc, second=0, microsecond=0)
    if candidate <= now:
        candidate += timedelta(days=1)
    while weekdays_only and candidate.weekday() >= 5:  # 5=Sat, 6=Sun
        candidate += timedelta(days=1)
    return candidate


class OutlookScheduler:
    def __init__(
        self,
        service: OutlookService,
        hour_utc: int,
        minute_utc: int,
        weekdays_only: bool = True,
    ) -> None:
        self._service = service
        self._hour = hour_utc
        self._minute = minute_utc
        self._weekdays_only = weekdays_only
        self._task: asyncio.Task | None = None
        self._stopping = asyncio.Event()

    @property
    def next_run(self) -> datetime:
        return next_run_at(
            datetime.now(timezone.utc), self._hour, self._minute, self._weekdays_only
        )

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._loop(), name="outlook-scheduler")
            logger.info(
                "outlook scheduler started (daily %02d:%02d UTC, weekdays_only=%s)",
                self._hour, self._minute, self._weekdays_only,
            )

    async def stop(self) -> None:
        self._stopping.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _loop(self) -> None:
        while not self._stopping.is_set():
            target = self.next_run
            delay = (target - datetime.now(timezone.utc)).total_seconds()
            logger.info("next scheduled outlook at %s (in %.0f min)", target, delay / 60)
            try:
                await asyncio.sleep(max(1.0, delay))
            except asyncio.CancelledError:
                return
            await self._run_once()

    async def _run_once(self) -> None:
        today = datetime.now(timezone.utc).date().isoformat()
        try:
            if await self._service.last_generated_date() == today:
                logger.info("outlook for %s already exists; skipping scheduled run", today)
                return
            outlook = await self._service.generate(trigger="scheduled", deliver=True)
            delivered = ", ".join(
                f"{d.channel}:{'ok' if d.ok else 'FAIL'}" for d in outlook.deliveries
            ) or "no channels configured"
            logger.info(
                "scheduled outlook generated (%s, writer=%s, deliveries: %s)",
                outlook.date, outlook.writer_source, delivered,
            )
        except Exception:  # noqa: BLE001 - the scheduler must survive any failure
            logger.exception("scheduled outlook generation failed")
