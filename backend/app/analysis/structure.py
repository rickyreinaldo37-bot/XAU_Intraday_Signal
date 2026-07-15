"""Market structure: Break of Structure (BOS) and Change of Character (CHoCH).

Walks the candles chronologically, tracking the most recent *confirmed*
swing high/low (a swing at index i is only known `right` bars later). A candle
CLOSE beyond the tracked swing level is a break:

- break in the direction of the prevailing internal trend -> BOS
- first break against the prevailing trend               -> CHoCH
"""
from __future__ import annotations

from app.schemas.analysis import StructureEvent, SwingPoint
from app.schemas.market import Candle


def detect_structure_events(
    candles: list[Candle],
    swings: list[SwingPoint],
    right: int = 3,
) -> list[StructureEvent]:
    events: list[StructureEvent] = []
    swings_by_confirm_index: dict[int, list[SwingPoint]] = {}
    for s in swings:
        swings_by_confirm_index.setdefault(s.index + right, []).append(s)

    last_high: SwingPoint | None = None
    last_low: SwingPoint | None = None
    trend: str | None = None  # "bullish" | "bearish" internal trend

    for i, candle in enumerate(candles):
        # Confirm any swings whose right-window completed at this bar.
        for s in swings_by_confirm_index.get(i, []):
            if s.kind == "high":
                last_high = s
            else:
                last_low = s

        if last_high is not None and candle.close > last_high.price:
            kind = "CHoCH" if trend == "bearish" else "BOS"
            events.append(
                StructureEvent(
                    kind=kind, direction="bullish", index=i, ts=candle.ts, price=last_high.price
                )
            )
            trend = "bullish"
            last_high = None  # consumed; wait for a new swing high
        elif last_low is not None and candle.close < last_low.price:
            kind = "CHoCH" if trend == "bullish" else "BOS"
            events.append(
                StructureEvent(
                    kind=kind, direction="bearish", index=i, ts=candle.ts, price=last_low.price
                )
            )
            trend = "bearish"
            last_low = None

    return events
