"""Cross-asset market data for the daily outlook.

- YahooMacroMarketProvider : daily OHLC for a configurable universe (gold,
  silver, DXY, US yields, S&P 500, WTI, VIX) via Yahoo's chart endpoint, plus
  FRED macro series (real yields, breakevens, broad dollar) when a free FRED
  API key is configured.
- FixtureMacroMarketProvider: deterministic offline data for tests/demo.

Each symbol is fetched independently; one failing symbol never breaks the
snapshot.
"""
from __future__ import annotations

import asyncio
import logging
import math
import random
import time
from datetime import date, timedelta

import httpx

from app.providers.base import MacroMarketProvider, ProviderError
from app.providers.prices import parse_yahoo_chart
from app.schemas.outlook import AssetUnit, DailySeries, MacroIndicator, MacroIndicators

logger = logging.getLogger(__name__)

_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) GoldAITerminal/1.0"}

# symbol -> (label, unit). Gold itself uses the app's configured symbol.
DEFAULT_UNIVERSE: list[tuple[str, str, AssetUnit]] = [
    ("GC=F", "Gold (COMEX front month)", "usd"),
    ("SI=F", "Silver (COMEX)", "usd"),
    ("DX-Y.NYB", "US Dollar Index (DXY)", "index"),
    ("^TNX", "US 10Y Treasury yield", "pct_yield"),
    ("^FVX", "US 5Y Treasury yield", "pct_yield"),
    ("^GSPC", "S&P 500", "index"),
    ("CL=F", "WTI crude oil", "usd"),
    ("^VIX", "VIX", "index"),
]

# FRED series fetched when FRED_API_KEY is set (free key: fred.stlouisfed.org)
FRED_SERIES: list[tuple[str, str]] = [
    ("DGS10", "US 10Y nominal yield"),
    ("DGS2", "US 2Y nominal yield"),
    ("DFII10", "US 10Y real yield (TIPS)"),
    ("T10YIE", "US 10Y breakeven inflation"),
    ("DTWEXBGS", "Broad USD index (Fed)"),
]


def parse_universe(raw: str) -> list[tuple[str, str, AssetUnit]]:
    """Parse 'SYMBOL|Label|unit;SYMBOL|Label|unit' from the env var."""
    out: list[tuple[str, str, AssetUnit]] = []
    for chunk in raw.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        parts = [p.strip() for p in chunk.split("|")]
        if not parts[0]:
            continue
        label = parts[1] if len(parts) > 1 and parts[1] else parts[0]
        unit = parts[2] if len(parts) > 2 and parts[2] in ("usd", "index", "pct_yield") else "usd"
        out.append((parts[0], label, unit))  # type: ignore[arg-type]
    return out


class YahooMacroMarketProvider(MacroMarketProvider):
    name = "yahoo+fred"

    def __init__(
        self,
        client: httpx.AsyncClient,
        gold_symbol: str = "GC=F",
        fred_api_key: str = "",
        universe: list[tuple[str, str, AssetUnit]] | None = None,
    ) -> None:
        self._client = client
        self._fred_key = fred_api_key
        base = universe or DEFAULT_UNIVERSE
        # Ensure the configured gold symbol is first in the universe.
        rest = [(s, l, u) for s, l, u in base if s != gold_symbol]
        gold_label = next((l for s, l, _ in base if s == gold_symbol), "Gold")
        self._universe: list[tuple[str, str, AssetUnit]] = [
            (gold_symbol, gold_label, "usd"), *rest
        ]

    @property
    def gold_symbol(self) -> str:
        return self._universe[0][0]

    async def _fetch_symbol(self, symbol: str, label: str, unit: AssetUnit) -> DailySeries | None:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
        try:
            resp = await self._client.get(
                url, params={"interval": "1d", "range": "1y"}, headers=_UA, timeout=20
            )
            resp.raise_for_status()
            candles = parse_yahoo_chart(resp.json())
        except Exception as exc:  # noqa: BLE001 - one symbol must not kill the snapshot
            logger.warning("daily series fetch failed for %s: %s", symbol, exc)
            return None
        if not candles:
            return None
        return DailySeries(
            symbol=symbol,
            label=label,
            unit=unit,
            ts=[c.ts for c in candles],
            opens=[c.open for c in candles],
            highs=[c.high for c in candles],
            lows=[c.low for c in candles],
            closes=[c.close for c in candles],
        )

    async def get_daily_closes(self, lookback_days: int = 260) -> dict[str, DailySeries]:
        tasks = [self._fetch_symbol(s, l, u) for s, l, u in self._universe]
        results = await asyncio.gather(*tasks)
        out: dict[str, DailySeries] = {}
        for series in results:
            if series is None:
                continue
            if lookback_days and len(series.closes) > lookback_days:
                series = series.model_copy(
                    update={
                        "ts": series.ts[-lookback_days:],
                        "opens": series.opens[-lookback_days:],
                        "highs": series.highs[-lookback_days:],
                        "lows": series.lows[-lookback_days:],
                        "closes": series.closes[-lookback_days:],
                    }
                )
            out[series.symbol] = series
        if not out:
            raise ProviderError("no daily market data could be fetched")
        return out

    async def get_macro_indicators(self) -> MacroIndicators:
        if not self._fred_key:
            return MacroIndicators(indicators=[], source="fred:disabled")
        tasks = [self._fetch_fred(series_id, label) for series_id, label in FRED_SERIES]
        results = await asyncio.gather(*tasks)
        indicators = [r for r in results if r is not None]
        return MacroIndicators(indicators=indicators, source="fred")

    async def _fetch_fred(self, series_id: str, label: str) -> MacroIndicator | None:
        start = (date.today() - timedelta(days=70)).isoformat()
        try:
            resp = await self._client.get(
                "https://api.stlouisfed.org/fred/series/observations",
                params={
                    "series_id": series_id,
                    "api_key": self._fred_key,
                    "file_type": "json",
                    "observation_start": start,
                    "sort_order": "asc",
                },
                timeout=20,
            )
            resp.raise_for_status()
            return parse_fred_observations(series_id, label, resp.json())
        except Exception as exc:  # noqa: BLE001
            logger.warning("FRED fetch failed for %s: %s", series_id, exc)
            return None


def parse_fred_observations(series_id: str, label: str, payload: dict) -> MacroIndicator | None:
    obs = payload.get("observations") or []
    values: list[tuple[str, float]] = []
    for row in obs:
        raw = row.get("value")
        if raw in (None, "", "."):
            continue  # FRED marks missing observations with "."
        try:
            values.append((row.get("date", ""), float(raw)))
        except (TypeError, ValueError):
            continue
    if not values:
        return None
    as_of, latest = values[-1]
    change_1w = latest - values[-6][1] if len(values) >= 6 else None
    change_1m = latest - values[-22][1] if len(values) >= 22 else None
    return MacroIndicator(
        series_id=series_id,
        label=label,
        value=round(latest, 3),
        as_of=as_of,
        change_1w=round(change_1w, 3) if change_1w is not None else None,
        change_1m=round(change_1m, 3) if change_1m is not None else None,
        unit="index" if series_id == "DTWEXBGS" else "%",
    )


class FixtureMacroMarketProvider(MacroMarketProvider):
    """Deterministic cross-asset data so the outlook runs fully offline."""

    name = "fixture"

    def __init__(self, seed: int = 7) -> None:
        self._seed = seed

    def _walk(self, base: float, drift: float, vol: float, n: int, seed_offset: int) -> list[float]:
        rng = random.Random(self._seed + seed_offset)
        out = [base]
        for i in range(1, n):
            wave = math.sin(i / 17.0) * vol * 0.5
            out.append(max(0.01, out[-1] * (1 + drift + rng.gauss(0, vol)) + wave))
        return out

    async def get_daily_closes(self, lookback_days: int = 260) -> dict[str, DailySeries]:
        n = min(lookback_days, 260)
        now = int(time.time())
        day = 86400
        ts = [now - (n - 1 - i) * day for i in range(n)]
        spec: list[tuple[str, str, AssetUnit, float, float, float, int]] = [
            ("GC=F", "Gold (COMEX front month)", "usd", 2600.0, 0.0006, 0.009, 1),
            ("SI=F", "Silver (COMEX)", "usd", 30.5, 0.0004, 0.014, 2),
            ("DX-Y.NYB", "US Dollar Index (DXY)", "index", 103.5, -0.0002, 0.004, 3),
            ("^TNX", "US 10Y Treasury yield", "pct_yield", 4.20, -0.0003, 0.008, 4),
            ("^FVX", "US 5Y Treasury yield", "pct_yield", 3.95, -0.0003, 0.008, 5),
            ("^GSPC", "S&P 500", "index", 5900.0, 0.0004, 0.008, 6),
            ("CL=F", "WTI crude oil", "usd", 71.0, 0.0001, 0.016, 7),
            ("^VIX", "VIX", "index", 16.0, 0.0, 0.05, 8),
        ]
        out: dict[str, DailySeries] = {}
        for symbol, label, unit, base, drift, vol, off in spec:
            closes = self._walk(base, drift, vol, n, off)
            highs = [c * 1.006 for c in closes]
            lows = [c * 0.994 for c in closes]
            opens = [closes[max(0, i - 1)] for i in range(n)]
            out[symbol] = DailySeries(
                symbol=symbol, label=label, unit=unit,
                ts=ts, opens=opens, highs=highs, lows=lows, closes=closes,
            )
        return out

    async def get_macro_indicators(self) -> MacroIndicators:
        today = date.today().isoformat()
        rows = [
            ("DGS10", "US 10Y nominal yield", 4.21, -0.06, -0.14, "%"),
            ("DGS2", "US 2Y nominal yield", 3.71, -0.04, -0.12, "%"),
            ("DFII10", "US 10Y real yield (TIPS)", 1.82, -0.05, -0.11, "%"),
            ("T10YIE", "US 10Y breakeven inflation", 2.39, -0.01, -0.03, "%"),
            ("DTWEXBGS", "Broad USD index (Fed)", 121.4, -0.5, -1.2, "index"),
        ]
        return MacroIndicators(
            indicators=[
                MacroIndicator(
                    series_id=s, label=l, value=v, as_of=today,
                    change_1w=w, change_1m=m, unit=u,
                )
                for s, l, v, w, m, u in rows
            ],
            source="fixture",
        )
