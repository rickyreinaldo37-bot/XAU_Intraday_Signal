"""Order block detection.

A bullish order block is the last bearish candle before a strong upward
impulse (displacement); a bearish order block is the last bullish candle
before a strong downward impulse. "Strong" means the move covers at least
`impulse_atr` ATRs within `impulse_window` bars of the block candle.

Zones are tracked forward: `mitigated` once price trades back into the zone,
`invalidated` once price closes through its far side.
"""
from __future__ import annotations

from app.schemas.analysis import OrderBlock
from app.schemas.market import Candle


def detect_order_blocks(
    candles: list[Candle],
    atr_series: list[float | None],
    impulse_atr: float = 1.5,
    impulse_window: int = 3,
    max_blocks: int = 6,
) -> list[OrderBlock]:
    blocks: list[OrderBlock] = []
    n = len(candles)

    for i in range(1, n - 1):
        a = atr_series[i]
        if a is None or a <= 0:
            continue
        c = candles[i]
        bearish_candle = c.close < c.open
        bullish_candle = c.close > c.open
        if not bearish_candle and not bullish_candle:
            continue

        window_end = min(n, i + 1 + impulse_window)
        if bearish_candle:
            # Candidate bullish OB: impulse up from this candle's high
            highest = max(candles[j].high for j in range(i + 1, window_end)) if window_end > i + 1 else c.high
            if highest - c.high >= impulse_atr * a:
                blocks.append(
                    OrderBlock(
                        kind="bullish",
                        index=i,
                        ts=c.ts,
                        top=c.high,
                        bottom=c.low,
                        strength=round(min(1.0, (highest - c.high) / (3.0 * a)), 3),
                    )
                )
        if bullish_candle:
            lowest = min(candles[j].low for j in range(i + 1, window_end)) if window_end > i + 1 else c.low
            if c.low - lowest >= impulse_atr * a:
                blocks.append(
                    OrderBlock(
                        kind="bearish",
                        index=i,
                        ts=c.ts,
                        top=c.high,
                        bottom=c.low,
                        strength=round(min(1.0, (c.low - lowest) / (3.0 * a)), 3),
                    )
                )

    # Track mitigation/invalidation forward of each block's impulse window.
    tracked: list[OrderBlock] = []
    for block in blocks:
        mitigated = False
        invalidated = False
        for j in range(block.index + impulse_window + 1, n):
            c = candles[j]
            if block.kind == "bullish":
                if c.low <= block.top:
                    mitigated = True
                if c.close < block.bottom:
                    invalidated = True
                    break
            else:
                if c.high >= block.bottom:
                    mitigated = True
                if c.close > block.top:
                    invalidated = True
                    break
        tracked.append(block.model_copy(update={"mitigated": mitigated, "invalidated": invalidated}))

    active = [b for b in tracked if not b.invalidated]
    return active[-max_blocks:]
