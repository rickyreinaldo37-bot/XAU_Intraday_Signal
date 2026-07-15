"""Fuse the four pillar scores into one bias + confidence."""
from __future__ import annotations

from app.schemas.signal import Bias, PillarScore, SignalResult

BULLISH_THRESHOLD = 15.0
BEARISH_THRESHOLD = -15.0


def fuse(
    pillars: list[PillarScore],
    weights: dict[str, float],
    now_ts: int,
    warnings: list[str] | None = None,
    price: float | None = None,
) -> SignalResult:
    warnings = list(warnings or [])

    weighted: list[PillarScore] = []
    numerator = 0.0
    effective_weight = 0.0
    total_weight = 0.0
    for pillar in pillars:
        w = max(0.0, weights.get(pillar.name, 0.0))
        total_weight += w
        wp = pillar.model_copy(update={"weight": round(w, 3)})
        weighted.append(wp)
        if pillar.coverage > 0:
            numerator += pillar.score * w * pillar.coverage
            effective_weight += w * pillar.coverage

    overall = numerator / effective_weight if effective_weight > 0 else 0.0
    overall = max(-100.0, min(100.0, overall))

    if overall >= BULLISH_THRESHOLD:
        bias: Bias = "bullish"
    elif overall <= BEARISH_THRESHOLD:
        bias = "bearish"
    else:
        bias = "neutral"

    # Agreement: weighted fraction of covered pillars pointing the same way.
    agreement = 1.0
    if bias != "neutral" and effective_weight > 0:
        sign = 1.0 if overall > 0 else -1.0
        agreeing = sum(
            p.weight * p.coverage
            for p in weighted
            if p.coverage > 0 and p.score * sign > 0
        )
        agreement = 0.5 + 0.5 * (agreeing / effective_weight)

    # Coverage: how much of the intended weight had data behind it.
    coverage_factor = effective_weight / total_weight if total_weight > 0 else 0.0
    coverage_factor = 0.6 + 0.4 * coverage_factor  # missing pillars dampen, not zero

    confidence = min(100.0, abs(overall) * 1.25) * agreement * coverage_factor

    for warning in warnings:
        if "high-impact" in warning.lower():
            confidence = min(confidence, 55.0)
        if "stale" in warning.lower():
            confidence = min(confidence, 40.0)

    if bias == "neutral":
        confidence = min(confidence, 35.0)

    return SignalResult(
        ts=now_ts,
        bias=bias,
        confidence=round(max(0.0, confidence), 1),
        overall_score=round(overall, 1),
        pillars=weighted,
        warnings=warnings,
        price=price,
    )
