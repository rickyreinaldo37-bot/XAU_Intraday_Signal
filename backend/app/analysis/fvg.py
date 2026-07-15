"""Fair value gap (imbalance) detection over 3-candle windows.

Bullish FVG: candle[i-1].high < candle[i+1].low  -> gap zone between them.
Bearish FVG: candle[i-1].low  > candle[i+1].high -> gap zone between them.
A gap is `filled` once a later candle trades through its far edge.
"""
from __future__ import annotations

from app.schemas.analysis import FairValueGap
from app.schemas.market import Candle


def detect_fvgs(
    candles: list[Candle],
    min_size: float = 0.0,
    max_gaps: int = 8,
) -> list[FairValueGap]:
    gaps: list[FairValueGap] = []
    n = len(candles)
    for i in range(1, n - 1):
        prev, mid, nxt = candles[i - 1], candles[i], candles[i + 1]
        if nxt.low > prev.high and (nxt.low - prev.high) >= min_size:
            gaps.append(
                FairValueGap(
                    kind="bullish", index=i, ts=mid.ts, top=nxt.low, bottom=prev.high
                )
            )
        elif prev.low > nxt.high and (prev.low - nxt.high) >= min_size:
            gaps.append(
                FairValueGap(
                    kind="bearish", index=i, ts=mid.ts, top=prev.low, bottom=nxt.high
                )
            )

    tracked: list[FairValueGap] = []
    for gap in gaps:
        filled = False
        for j in range(gap.index + 2, n):
            c = candles[j]
            if gap.kind == "bullish" and c.low <= gap.bottom:
                filled = True
                break
            if gap.kind == "bearish" and c.high >= gap.top:
                filled = True
                break
        tracked.append(gap.model_copy(update={"filled": filled}))

    open_gaps = [g for g in tracked if not g.filled]
    return open_gaps[-max_gaps:]
