"""Trend assessment from swing structure + EMA alignment."""
from __future__ import annotations

from app.analysis.indicators import ema, last_value
from app.schemas.analysis import SwingPoint, TrendAssessment
from app.schemas.market import Candle


def assess_trend(
    candles: list[Candle],
    swings: list[SwingPoint],
    fast_period: int = 20,
    slow_period: int = 50,
) -> TrendAssessment:
    closes = [c.close for c in candles]
    ema_fast = last_value(ema(closes, fast_period))
    ema_slow = last_value(ema(closes, slow_period))
    evidence: list[str] = []

    # --- Swing structure: compare the last two highs and last two lows ---
    highs = [s for s in swings if s.kind == "high"][-3:]
    lows = [s for s in swings if s.kind == "low"][-3:]
    structure = "mixed"
    structure_vote = 0
    if len(highs) >= 2 and len(lows) >= 2:
        hh = highs[-1].price > highs[-2].price
        hl = lows[-1].price > lows[-2].price
        lh = highs[-1].price < highs[-2].price
        ll = lows[-1].price < lows[-2].price
        if hh and hl:
            structure, structure_vote = "HH/HL", 1
            evidence.append("Price is printing higher highs and higher lows")
        elif lh and ll:
            structure, structure_vote = "LH/LL", -1
            evidence.append("Price is printing lower highs and lower lows")
        else:
            evidence.append("Swing structure is mixed (no clean HH/HL or LH/LL sequence)")

    # --- EMA alignment ---
    ema_vote = 0
    if ema_fast is not None and ema_slow is not None:
        last_close = closes[-1]
        if ema_fast > ema_slow and last_close > ema_fast:
            ema_vote = 1
            evidence.append(f"EMA{fast_period} above EMA{slow_period} with price above both")
        elif ema_fast < ema_slow and last_close < ema_fast:
            ema_vote = -1
            evidence.append(f"EMA{fast_period} below EMA{slow_period} with price below both")
        elif ema_fast > ema_slow:
            ema_vote = 0.5
            evidence.append(f"EMA{fast_period} above EMA{slow_period}, price pulling back")
        elif ema_fast < ema_slow:
            ema_vote = -0.5
            evidence.append(f"EMA{fast_period} below EMA{slow_period}, price pulling back")

    total = structure_vote + ema_vote
    if total >= 1.5:
        direction, strength = "up", min(1.0, total / 2.0)
    elif total <= -1.5:
        direction, strength = "down", min(1.0, -total / 2.0)
    elif total >= 1.0:
        direction, strength = "up", 0.5
    elif total <= -1.0:
        direction, strength = "down", 0.5
    else:
        direction, strength = "sideways", abs(total) / 2.0

    return TrendAssessment(
        direction=direction,
        strength=round(strength, 3),
        structure=structure,
        ema_fast=ema_fast,
        ema_slow=ema_slow,
        evidence=evidence,
    )
