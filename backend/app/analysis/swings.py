"""Fractal swing-point detection (the foundation for structure analysis)."""
from __future__ import annotations

from app.schemas.analysis import SwingPoint
from app.schemas.market import Candle


def find_swings(candles: list[Candle], left: int = 3, right: int = 3) -> list[SwingPoint]:
    """A swing high is a bar whose high exceeds the highs of `left` bars before
    and `right` bars after it (ties resolved toward the earlier bar). Swing
    lows are the mirror. Returned in chronological order."""
    swings: list[SwingPoint] = []
    n = len(candles)
    for i in range(left, n - right):
        c = candles[i]
        is_high = all(c.high > candles[i - k].high for k in range(1, left + 1)) and all(
            c.high >= candles[i + k].high for k in range(1, right + 1)
        )
        is_low = all(c.low < candles[i - k].low for k in range(1, left + 1)) and all(
            c.low <= candles[i + k].low for k in range(1, right + 1)
        )
        if is_high:
            swings.append(SwingPoint(index=i, ts=c.ts, price=c.high, kind="high"))
        if is_low:
            swings.append(SwingPoint(index=i, ts=c.ts, price=c.low, kind="low"))
    return swings
