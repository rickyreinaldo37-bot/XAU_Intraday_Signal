"""Economic calendar providers.

Default chain: TradingView economic calendar (includes actual/forecast and
importance) -> ForexFactory weekly JSON -> fixtures. An InvestingLive adapter
slot is included: point INVESTINGLIVE_CALENDAR_URL at a JSON feed once you
have API access there, and select CALENDAR_PROVIDER=investinglive.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone

import httpx

from app.providers.base import CalendarProvider, ProviderError
from app.schemas.calendar import EconomicEvent, Impact

logger = logging.getLogger(__name__)

_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) GoldAITerminal/1.0"}


def _iso_to_ts(raw: str) -> int:
    cleaned = raw.strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(cleaned)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


class TradingViewCalendarProvider(CalendarProvider):
    name = "tradingview"

    def __init__(self, client: httpx.AsyncClient, countries: list[str] | None = None) -> None:
        self._client = client
        self._countries = countries or ["US"]

    async def get_events(self, hours_back: int, hours_forward: int) -> list[EconomicEvent]:
        now = datetime.now(timezone.utc)
        params = {
            "from": (now - timedelta(hours=hours_back)).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "to": (now + timedelta(hours=hours_forward)).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "countries": ",".join(self._countries),
        }
        resp = await self._client.get(
            "https://economic-calendar.tradingview.com/events",
            params=params,
            headers={**_UA, "Origin": "https://www.tradingview.com"},
            timeout=20,
        )
        resp.raise_for_status()
        payload = resp.json()
        rows = payload.get("result") or []
        if not isinstance(rows, list):
            raise ProviderError("tradingview calendar: unexpected payload")
        return [self._to_event(row) for row in rows if row.get("date")]

    def _to_event(self, row: dict) -> EconomicEvent:
        importance = row.get("importance")
        impact: Impact = {1: "high", 0: "medium", -1: "low"}.get(importance, "none")
        return EconomicEvent(
            title=str(row.get("title") or row.get("indicator") or "event"),
            country=str(row.get("currency") or row.get("country") or "US").upper(),
            ts=_iso_to_ts(str(row["date"])),
            impact=impact,
            actual=_fmt(row.get("actual"), row.get("unit")),
            forecast=_fmt(row.get("forecast"), row.get("unit")),
            previous=_fmt(row.get("previous"), row.get("unit")),
            source=self.name,
        )


def _fmt(value, unit) -> str | None:
    if value is None or value == "":
        return None
    suffix = "%" if unit == "%" else ""
    return f"{value}{suffix}"


class ForexFactoryCalendarProvider(CalendarProvider):
    """Weekly JSON published by ForexFactory (no actuals, good schedule)."""

    name = "forexfactory"
    URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"

    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def get_events(self, hours_back: int, hours_forward: int) -> list[EconomicEvent]:
        resp = await self._client.get(self.URL, headers=_UA, timeout=20)
        resp.raise_for_status()
        rows = resp.json()
        if not isinstance(rows, list):
            raise ProviderError("forexfactory calendar: unexpected payload")
        now = int(time.time())
        lo, hi = now - hours_back * 3600, now + hours_forward * 3600
        events: list[EconomicEvent] = []
        for row in rows:
            try:
                ts = _iso_to_ts(str(row["date"]))
            except (KeyError, ValueError):
                continue
            if not (lo <= ts <= hi):
                continue
            impact_raw = str(row.get("impact", "")).lower()
            impact: Impact = impact_raw if impact_raw in ("high", "medium", "low") else "none"
            events.append(
                EconomicEvent(
                    title=str(row.get("title", "event")),
                    country=str(row.get("country", "")).upper(),
                    ts=ts,
                    impact=impact,
                    actual=row.get("actual") or None,
                    forecast=row.get("forecast") or None,
                    previous=row.get("previous") or None,
                    source=self.name,
                )
            )
        return events


class InvestingLiveCalendarProvider(CalendarProvider):
    """Adapter for an InvestingLive (or any custom) JSON calendar endpoint.

    Expected schema per item: {"title","country","date","impact",
    "actual","forecast","previous"} with ISO-8601 dates. Configure via
    INVESTINGLIVE_CALENDAR_URL.
    """

    name = "investinglive"

    def __init__(self, client: httpx.AsyncClient, url: str) -> None:
        if not url:
            raise ProviderError("INVESTINGLIVE_CALENDAR_URL is not configured")
        self._client = client
        self._url = url

    async def get_events(self, hours_back: int, hours_forward: int) -> list[EconomicEvent]:
        resp = await self._client.get(self._url, headers=_UA, timeout=20)
        resp.raise_for_status()
        rows = resp.json()
        if not isinstance(rows, list):
            raise ProviderError("investinglive calendar: expected a JSON array")
        now = int(time.time())
        lo, hi = now - hours_back * 3600, now + hours_forward * 3600
        events: list[EconomicEvent] = []
        for row in rows:
            try:
                ts = _iso_to_ts(str(row["date"]))
            except (KeyError, ValueError):
                continue
            if not (lo <= ts <= hi):
                continue
            impact_raw = str(row.get("impact", "")).lower()
            impact: Impact = impact_raw if impact_raw in ("high", "medium", "low") else "none"
            events.append(
                EconomicEvent(
                    title=str(row.get("title", "event")),
                    country=str(row.get("country", "")).upper(),
                    ts=ts,
                    impact=impact,
                    actual=row.get("actual") or None,
                    forecast=row.get("forecast") or None,
                    previous=row.get("previous") or None,
                    source=self.name,
                )
            )
        return events


class FixtureCalendarProvider(CalendarProvider):
    """Deterministic sample events for offline development."""

    name = "fixture"

    async def get_events(self, hours_back: int, hours_forward: int) -> list[EconomicEvent]:
        now = int(time.time())
        return [
            EconomicEvent(
                title="CPI y/y", country="USD", ts=now - 5 * 3600, impact="high",
                actual="2.9%", forecast="3.1%", previous="3.2%", source=self.name,
            ),
            EconomicEvent(
                title="Core CPI m/m", country="USD", ts=now - 5 * 3600, impact="high",
                actual="0.2%", forecast="0.3%", previous="0.3%", source=self.name,
            ),
            EconomicEvent(
                title="Unemployment Claims", country="USD", ts=now - 26 * 3600, impact="medium",
                actual="235K", forecast="228K", previous="230K", source=self.name,
            ),
            EconomicEvent(
                title="FOMC Member Speech", country="USD", ts=now + 3 * 3600, impact="medium",
                source=self.name,
            ),
            EconomicEvent(
                title="Retail Sales m/m", country="USD", ts=now + 20 * 3600, impact="high",
                forecast="0.4%", previous="0.6%", source=self.name,
            ),
        ]


class ChainedCalendarProvider(CalendarProvider):
    """Tries each provider in order; first non-empty result wins."""

    name = "chained"

    def __init__(self, providers: list[CalendarProvider]) -> None:
        self._providers = providers

    async def get_events(self, hours_back: int, hours_forward: int) -> list[EconomicEvent]:
        last_error: Exception | None = None
        for provider in self._providers:
            try:
                events = await provider.get_events(hours_back, hours_forward)
                if events:
                    self.name = provider.name
                    return events
            except Exception as exc:  # noqa: BLE001 - fall through the chain
                logger.warning("calendar provider %s failed: %s", provider.name, exc)
                last_error = exc
        if last_error is not None:
            raise ProviderError(f"all calendar providers failed: {last_error}")
        return []
