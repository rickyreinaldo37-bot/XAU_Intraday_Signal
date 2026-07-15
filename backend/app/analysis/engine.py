"""Orchestrates the technical modules into a single TechnicalSummary."""
from __future__ import annotations

from app.analysis.fvg import detect_fvgs
from app.analysis.indicators import atr, ema, last_value, macd, rsi
from app.analysis.levels import find_levels
from app.analysis.orderblocks import detect_order_blocks
from app.analysis.structure import detect_structure_events
from app.analysis.swings import find_swings
from app.analysis.trend import assess_trend
from app.schemas.analysis import IndicatorSnapshot, TechnicalSummary
from app.schemas.market import Candle

SWING_WINDOW = 3


def analyze(candles: list[Candle], timeframe: str) -> TechnicalSummary:
    if len(candles) < 60:
        raise ValueError(f"need at least 60 candles to analyze, got {len(candles)}")

    closes = [c.close for c in candles]
    swings = find_swings(candles, left=SWING_WINDOW, right=SWING_WINDOW)
    trend = assess_trend(candles, swings)

    atr_series = atr(candles, 14)
    atr_now = last_value(atr_series) or (candles[-1].high - candles[-1].low)
    last_price = closes[-1]

    levels = find_levels(swings, last_price, tolerance=max(atr_now * 0.25, 1e-9))
    structure_events = detect_structure_events(candles, swings, right=SWING_WINDOW)
    order_blocks = detect_order_blocks(candles, atr_series)
    fvgs = detect_fvgs(candles, min_size=atr_now * 0.15)

    macd_line, macd_sig, macd_hist = macd(closes)
    indicators = IndicatorSnapshot(
        rsi=_round(last_value(rsi(closes, 14))),
        macd=_round(last_value(macd_line), 4),
        macd_signal=_round(last_value(macd_sig), 4),
        macd_hist=_round(last_value(macd_hist), 4),
        atr=_round(atr_now, 3),
        ema_fast=_round(last_value(ema(closes, 20)), 3),
        ema_slow=_round(last_value(ema(closes, 50)), 3),
    )

    return TechnicalSummary(
        timeframe=timeframe,
        as_of_ts=candles[-1].ts,
        last_price=last_price,
        trend=trend,
        levels=levels,
        structure_events=structure_events[-10:],
        order_blocks=order_blocks,
        fvgs=fvgs,
        swings=swings[-20:],
        indicators=indicators,
    )


def _round(v: float | None, ndigits: int = 2) -> float | None:
    return None if v is None else round(v, ndigits)
