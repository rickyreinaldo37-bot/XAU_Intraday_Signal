"""Positioning data: CFTC Commitment of Traders + GLD ETF holdings.

- CFTC: weekly disaggregated COT report via the CFTC's public Socrata API
  (no key required). We track managed-money positioning in COMEX gold
  futures - the classic "speculative positioning" gauge in gold research.
- GLD:  SPDR Gold Shares publishes a daily CSV with total tonnes in trust,
  the most-watched proxy for Western ETF investment demand.

Both sources degrade to None on failure; the outlook then simply notes that
positioning data is unavailable rather than blocking the report.
"""
from __future__ import annotations

import csv
import io
import logging

import httpx

from app.providers.base import PositioningProvider
from app.schemas.outlook import CotReport, EtfHoldings, PositioningSnapshot

logger = logging.getLogger(__name__)

_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) GoldAITerminal/1.0"}

COT_API_URL = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"
GLD_CSV_URL = "https://www.spdrgoldshares.com/assets/dynamic/GLD/GLD_US_archive_EN.csv"


def parse_cot_rows(rows: list[dict]) -> CotReport | None:
    """Rows come newest-first from the Socrata query."""
    reports: list[tuple[str, int, int, int | None]] = []
    for row in rows:
        try:
            long_all = int(float(row["m_money_positions_long_all"]))
            short_all = int(float(row["m_money_positions_short_all"]))
        except (KeyError, TypeError, ValueError):
            continue
        raw_date = str(row.get("report_date_as_yyyy_mm_dd", ""))[:10]
        oi: int | None
        try:
            oi = int(float(row.get("open_interest_all", "")))
        except (TypeError, ValueError):
            oi = None
        reports.append((raw_date, long_all, short_all, oi))
    if not reports:
        return None
    date0, long0, short0, oi0 = reports[0]
    net0 = long0 - short0
    change: int | None = None
    if len(reports) > 1:
        _, long1, short1, _ = reports[1]
        change = net0 - (long1 - short1)
    return CotReport(
        report_date=date0,
        managed_money_long=long0,
        managed_money_short=short0,
        managed_money_net=net0,
        net_change_1w=change,
        open_interest=oi0,
    )


def parse_gld_csv(text: str) -> EtfHoldings | None:
    """Extract the last few 'tonnes in the trust' rows from SPDR's archive CSV.

    The file's header row names change occasionally, so we locate the header
    by substring match ('tonnes') and the date column by position 0.
    """
    reader = csv.reader(io.StringIO(text))
    tonnes_idx: int | None = None
    rows: list[tuple[str, float]] = []
    for row in reader:
        if not row:
            continue
        if tonnes_idx is None:
            for i, cell in enumerate(row):
                if "tonne" in cell.lower():
                    tonnes_idx = i
                    break
            continue
        if len(row) <= tonnes_idx:
            continue
        raw = row[tonnes_idx].replace(",", "").strip()
        try:
            tonnes = float(raw)
        except ValueError:
            continue
        date_cell = row[0].strip()
        if date_cell and tonnes > 0:
            rows.append((date_cell, tonnes))
    if not rows:
        return None
    as_of, tonnes = rows[-1]
    change_1d = round(tonnes - rows[-2][1], 2) if len(rows) >= 2 else None
    change_1w = round(tonnes - rows[-6][1], 2) if len(rows) >= 6 else None
    return EtfHoldings(
        as_of=as_of,
        tonnes=round(tonnes, 2),
        change_1d_tonnes=change_1d,
        change_1w_tonnes=change_1w,
        fund="GLD",
        source="spdrgoldshares.com",
    )


class CftcPositioningProvider(PositioningProvider):
    name = "cftc+gld"

    def __init__(self, client: httpx.AsyncClient, gld_csv_url: str = GLD_CSV_URL) -> None:
        self._client = client
        self._gld_url = gld_csv_url

    async def get_positioning(self) -> PositioningSnapshot:
        return PositioningSnapshot(cot=await self._fetch_cot(), etf=await self._fetch_gld())

    async def _fetch_cot(self) -> CotReport | None:
        params = {
            "$where": "upper(market_and_exchange_names) like 'GOLD - COMMODITY EXCHANGE%'",
            "$order": "report_date_as_yyyy_mm_dd DESC",
            "$limit": "6",
        }
        try:
            resp = await self._client.get(COT_API_URL, params=params, headers=_UA, timeout=25)
            resp.raise_for_status()
            return parse_cot_rows(resp.json())
        except Exception as exc:  # noqa: BLE001
            logger.warning("CFTC COT fetch failed: %s", exc)
            return None

    async def _fetch_gld(self) -> EtfHoldings | None:
        if not self._gld_url:
            return None
        try:
            resp = await self._client.get(
                self._gld_url, headers=_UA, timeout=40, follow_redirects=True
            )
            resp.raise_for_status()
            return parse_gld_csv(resp.text)
        except Exception as exc:  # noqa: BLE001
            logger.warning("GLD holdings fetch failed: %s", exc)
            return None


class FixturePositioningProvider(PositioningProvider):
    name = "fixture"

    async def get_positioning(self) -> PositioningSnapshot:
        return PositioningSnapshot(
            cot=CotReport(
                report_date="2026-07-07",
                managed_money_long=178_400,
                managed_money_short=42_100,
                managed_money_net=136_300,
                net_change_1w=8_650,
                open_interest=452_000,
                source="fixture",
            ),
            etf=EtfHoldings(
                as_of="2026-07-14",
                tonnes=902.4,
                change_1d_tonnes=1.7,
                change_1w_tonnes=6.3,
                fund="GLD",
                source="fixture",
            ),
        )


class DisabledPositioningProvider(PositioningProvider):
    name = "none"

    async def get_positioning(self) -> PositioningSnapshot:
        return PositioningSnapshot()
