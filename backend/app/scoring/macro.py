"""Macro pillar: score recent economic-data surprises for their gold impact.

Convention: a *positive surprise* (actual above forecast) on growth,
inflation, or labor-strength indicators is USD-positive / rate-hawkish and
therefore *bearish* for gold intraday. Indicators where a higher print is
USD-negative (unemployment rate, jobless claims) carry the opposite sign.
"""
from __future__ import annotations

import math

from app.schemas.calendar import EconomicEvent
from app.schemas.signal import PillarScore
from app.scoring.numparse import parse_numeric

# (keyword, gold_sign_for_positive_surprise, label)
_INDICATOR_SIGNS: list[tuple[str, float, str]] = [
    ("unemployment rate", +1.0, "labor weakness"),
    ("jobless claims", +1.0, "labor weakness"),
    ("nonfarm", -1.0, "labor strength"),
    ("non-farm", -1.0, "labor strength"),
    ("payroll", -1.0, "labor strength"),
    ("cpi", -1.0, "inflation (rate-hawkish)"),
    ("ppi", -1.0, "inflation (rate-hawkish)"),
    ("pce", -1.0, "inflation (rate-hawkish)"),
    ("inflation", -1.0, "inflation (rate-hawkish)"),
    ("gdp", -1.0, "growth"),
    ("retail sales", -1.0, "consumer strength"),
    ("pmi", -1.0, "activity"),
    ("ism", -1.0, "activity"),
    ("consumer confidence", -1.0, "sentiment"),
    ("industrial production", -1.0, "activity"),
    ("durable goods", -1.0, "activity"),
    ("housing starts", -1.0, "activity"),
    ("interest rate", -1.0, "policy rate"),
    ("rate decision", -1.0, "policy rate"),
]

_IMPACT_WEIGHT = {"high": 1.0, "medium": 0.5, "low": 0.2, "none": 0.1}
_HALF_LIFE_HOURS = 12.0


def classify_indicator(title: str) -> tuple[float, str] | None:
    lowered = title.lower()
    for keyword, sign, label in _INDICATOR_SIGNS:
        if keyword in lowered:
            return sign, label
    return None


def surprise_z(actual: float, forecast: float, previous: float | None) -> float:
    """Normalised surprise in [-2, 2]. Scale is the larger of |forecast| and
    |previous| so percent-style and count-style figures both behave."""
    scale = max(abs(forecast), abs(previous) if previous is not None else 0.0, 1e-9)
    z = (actual - forecast) / scale
    return max(-2.0, min(2.0, z * 10.0))  # 10% deviation from scale == full unit


def score_macro(
    events: list[EconomicEvent],
    now_ts: int,
    lookback_hours: int = 36,
    currencies: list[str] | None = None,
) -> PillarScore:
    currencies = currencies or ["USD"]
    evidence: list[str] = []
    total = 0.0
    weight_sum = 0.0
    scored_events = 0

    for event in events:
        if event.country.upper() not in currencies:
            continue
        age_hours = (now_ts - event.ts) / 3600.0
        if age_hours < 0 or age_hours > lookback_hours:
            continue
        actual = parse_numeric(event.actual)
        forecast = parse_numeric(event.forecast)
        if actual is None or forecast is None:
            continue
        classification = classify_indicator(event.title)
        if classification is None:
            continue
        sign, label = classification
        previous = parse_numeric(event.previous)
        z = surprise_z(actual, forecast, previous)
        if z == 0.0:
            continue
        impact_w = _IMPACT_WEIGHT.get(event.impact, 0.1)
        decay = math.exp(-age_hours / _HALF_LIFE_HOURS)
        contribution = sign * z / 2.0 * impact_w * decay  # in [-1, 1]
        total += contribution
        weight_sum += impact_w * decay
        scored_events += 1
        direction = "bullish" if contribution > 0 else "bearish"
        evidence.append(
            f"{event.title}: actual {event.actual} vs forecast {event.forecast} "
            f"({label}) -> {direction} gold"
        )

    if scored_events == 0:
        return PillarScore(
            name="macro",
            score=0.0,
            weight=0.0,
            coverage=0.0,
            evidence=["No scored macro releases in the lookback window"],
        )

    normalised = total / max(weight_sum, 1e-9)  # -1..1
    score = max(-100.0, min(100.0, normalised * 100.0))
    coverage = min(1.0, 0.4 + 0.2 * scored_events)
    return PillarScore(
        name="macro",
        score=round(score, 1),
        weight=0.0,
        coverage=round(coverage, 2),
        evidence=evidence[:6],
    )


def upcoming_high_impact(
    events: list[EconomicEvent],
    now_ts: int,
    horizon_hours: float = 2.0,
    currencies: list[str] | None = None,
) -> list[EconomicEvent]:
    currencies = currencies or ["USD"]
    horizon = now_ts + horizon_hours * 3600
    return [
        e
        for e in events
        if e.impact == "high"
        and e.country.upper() in currencies
        and now_ts <= e.ts <= horizon
        and e.actual in (None, "")
    ]
