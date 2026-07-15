"""FedWatch-style rate-probability providers.

CME does not expose a free public FedWatch API, so the default provider
derives probabilities from 30-day Fed Funds futures (ZQ) prices using the
same methodology CME documents. You can also paste the official numbers via
FEDWATCH_STATIC_JSON (provider=static), which the UI labels as manual input.
"""
from __future__ import annotations

import json
import logging
import time
from datetime import date, datetime, timezone

import httpx

from app.core.config import Settings
from app.providers.base import FedWatchProvider, ProviderError
from app.providers.prices import parse_yahoo_chart
from app.schemas.fedwatch import FedWatchOutlook
from app.scoring.fedwatch_math import (
    expected_move_from_probabilities,
    implied_rate_from_price,
    move_probabilities,
    next_meeting,
    solve_post_meeting_rate,
    zq_symbol_for,
)

logger = logging.getLogger(__name__)
_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) GoldAITerminal/1.0"}


class FedFundsFuturesProvider(FedWatchProvider):
    name = "fedfunds"

    def __init__(self, client: httpx.AsyncClient, settings: Settings) -> None:
        self._client = client
        self._settings = settings

    async def get_outlook(self) -> FedWatchOutlook | None:
        today = datetime.now(timezone.utc).date()
        meeting = next_meeting(self._settings.fomc_meeting_dates, today)
        if meeting is None:
            return None

        price = await self._latest_future_price(zq_symbol_for(meeting))
        if price is None:
            # Front-month continuous contract as a fallback when the specific
            # contract symbol is not available on Yahoo.
            price = await self._latest_future_price("ZQ=F")
            if price is None:
                raise ProviderError("no fed funds futures price available")

        r_pre = self._settings.effective_fed_rate
        implied_avg = implied_rate_from_price(price)
        r_post = solve_post_meeting_rate(implied_avg, r_pre, meeting)
        if r_post is None:
            r_post = implied_avg
        expected_bps = (r_post - r_pre) * 100.0
        # Clamp to a plausible one-meeting window before bucketing.
        expected_bps = max(-75.0, min(75.0, expected_bps))
        probabilities = move_probabilities(expected_bps)

        return FedWatchOutlook(
            meeting_date=meeting.isoformat(),
            days_to_meeting=(meeting - today).days,
            current_target_range=self._settings.fed_target_range,
            probabilities=probabilities,
            expected_move_bps=round(expected_move_from_probabilities(probabilities), 1),
            implied_post_meeting_rate=round(r_post, 3),
            source=self.name,
            as_of_ts=int(time.time()),
            note=(
                "Derived from 30-day Fed Funds futures (CME FedWatch methodology). "
                "For official numbers see cmegroup.com FedWatch."
            ),
        )

    async def _latest_future_price(self, symbol: str) -> float | None:
        try:
            resp = await self._client.get(
                f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
                params={"interval": "1d", "range": "5d"},
                headers=_UA,
                timeout=15,
            )
            resp.raise_for_status()
            candles = parse_yahoo_chart(resp.json())
            return candles[-1].close if candles else None
        except Exception as exc:  # noqa: BLE001
            logger.warning("fed funds future %s fetch failed: %s", symbol, exc)
            return None


class StaticFedWatchProvider(FedWatchProvider):
    """Manual override: paste FedWatch numbers into FEDWATCH_STATIC_JSON."""

    name = "static"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def get_outlook(self) -> FedWatchOutlook | None:
        raw = self._settings.fedwatch_static_json.strip()
        if not raw:
            raise ProviderError("FEDWATCH_STATIC_JSON is empty")
        data = json.loads(raw)
        probabilities = {str(k): float(v) for k, v in data["probabilities"].items()}
        meeting = date.fromisoformat(data["meeting_date"])
        today = datetime.now(timezone.utc).date()
        return FedWatchOutlook(
            meeting_date=meeting.isoformat(),
            days_to_meeting=(meeting - today).days,
            current_target_range=self._settings.fed_target_range,
            probabilities=probabilities,
            expected_move_bps=round(expected_move_from_probabilities(probabilities), 1),
            source=self.name,
            as_of_ts=int(time.time()),
            note="Manually supplied probabilities (FEDWATCH_STATIC_JSON).",
        )


class FixtureFedWatchProvider(FedWatchProvider):
    name = "fixture"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def get_outlook(self) -> FedWatchOutlook | None:
        today = datetime.now(timezone.utc).date()
        meeting = next_meeting(self._settings.fomc_meeting_dates, today) or today
        probabilities = {"-25": 0.58, "0": 0.42}
        return FedWatchOutlook(
            meeting_date=meeting.isoformat(),
            days_to_meeting=(meeting - today).days,
            current_target_range=self._settings.fed_target_range,
            probabilities=probabilities,
            expected_move_bps=round(expected_move_from_probabilities(probabilities), 1),
            source=self.name,
            as_of_ts=int(time.time()),
            note="Fixture data for offline development.",
        )


class ChainedFedWatchProvider(FedWatchProvider):
    name = "chained"

    def __init__(self, providers: list[FedWatchProvider]) -> None:
        self._providers = providers

    async def get_outlook(self) -> FedWatchOutlook | None:
        for provider in self._providers:
            try:
                outlook = await provider.get_outlook()
                if outlook is not None:
                    self.name = provider.name
                    return outlook
            except Exception as exc:  # noqa: BLE001
                logger.warning("fedwatch provider %s failed: %s", provider.name, exc)
        return None
