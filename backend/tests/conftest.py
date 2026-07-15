from __future__ import annotations

import math

from app.schemas.market import Candle

TS0 = 1_700_000_000
STEP = 900  # 15m


def candle(i: int, o: float, h: float, l: float, c: float, v: float = 0.0) -> Candle:
    assert h >= max(o, c) and l <= min(o, c), f"invalid candle at {i}"
    return Candle(ts=TS0 + i * STEP, open=o, high=h, low=l, close=c, volume=v)


def candles_from_hlc(rows: list[tuple[float, float, float]]) -> list[Candle]:
    """Build candles from (high, low, close); open = previous close."""
    out: list[Candle] = []
    prev_close = rows[0][2]
    for i, (h, l, c) in enumerate(rows):
        o = min(max(prev_close, l), h)  # clamp open into the bar's range
        out.append(candle(i, o, h, l, c))
        prev_close = c
    return out


def rising_zigzag(n: int = 200, slope: float = 0.5, amplitude: float = 3.0) -> list[Candle]:
    """Uptrending zigzag: makes clean HH/HL swings for trend/structure tests."""
    rows: list[tuple[float, float, float]] = []
    for i in range(n):
        base = 100.0 + i * slope
        wave = amplitude * math.sin(i * 2 * math.pi / 10.0)
        value = base + wave
        rows.append((value + 0.6, value - 0.6, value))
    return candles_from_hlc(rows)
