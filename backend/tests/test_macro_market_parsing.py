from __future__ import annotations

import asyncio

from app.providers.macro_market import (
    FixtureMacroMarketProvider,
    parse_fred_observations,
    parse_universe,
)


def test_parse_fred_observations_skips_missing_and_computes_changes():
    observations = [{"date": f"2026-06-{d:02d}", "value": str(4.0 + d * 0.01)} for d in range(1, 25)]
    observations.insert(10, {"date": "2026-06-99", "value": "."})  # FRED missing marker
    payload = {"observations": observations}
    ind = parse_fred_observations("DGS10", "US 10Y", payload)
    assert ind is not None
    assert ind.series_id == "DGS10"
    assert ind.value == 4.24
    assert ind.as_of == "2026-06-24"
    assert ind.change_1w == round(4.24 - 4.19, 3)   # 5 observations back
    assert ind.change_1m == round(4.24 - 4.03, 3)   # 21 observations back


def test_parse_fred_observations_empty():
    assert parse_fred_observations("DGS10", "US 10Y", {"observations": []}) is None
    assert parse_fred_observations("DGS10", "US 10Y", {}) is None
    assert (
        parse_fred_observations("DGS10", "US 10Y", {"observations": [{"date": "x", "value": "."}]})
        is None
    )


def test_parse_universe():
    parsed = parse_universe("GC=F|Gold|usd; ^TNX|US 10Y|pct_yield;BAD_UNIT|X|weird;JUSTSYM")
    assert ("GC=F", "Gold", "usd") in parsed
    assert ("^TNX", "US 10Y", "pct_yield") in parsed
    assert ("BAD_UNIT", "X", "usd") in parsed  # unknown unit falls back to usd
    assert ("JUSTSYM", "JUSTSYM", "usd") in parsed
    assert parse_universe("") == []


def test_fixture_provider_consistent_series():
    provider = FixtureMacroMarketProvider()
    series = asyncio.run(provider.get_daily_closes(120))
    assert "GC=F" in series and "DX-Y.NYB" in series and "^TNX" in series
    gold = series["GC=F"]
    assert len(gold.closes) == len(gold.ts) == len(gold.highs) == len(gold.lows) == 120
    assert list(series)[0] == "GC=F"  # gold first: the service keys derived stats off it
    macro = asyncio.run(provider.get_macro_indicators())
    assert any(i.series_id == "DFII10" for i in macro.indicators)
