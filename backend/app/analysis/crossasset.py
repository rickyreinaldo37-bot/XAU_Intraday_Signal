"""Pure cross-asset statistics for the daily outlook.

All functions operate on plain close-price series (oldest -> newest) so they
are trivially unit-testable and independent of any data provider.
"""
from __future__ import annotations

import math

TRADING_DAYS_PER_YEAR = 252


def pct_change(series: list[float], periods: int = 1) -> float | None:
    """Percent change between the last value and `periods` bars earlier."""
    if len(series) <= periods:
        return None
    prev = series[-1 - periods]
    if prev == 0:
        return None
    return (series[-1] - prev) / abs(prev) * 100.0


def abs_change(series: list[float], periods: int = 1) -> float | None:
    if len(series) <= periods:
        return None
    return series[-1] - series[-1 - periods]


def daily_returns(series: list[float]) -> list[float]:
    out: list[float] = []
    for prev, cur in zip(series, series[1:]):
        if prev != 0:
            out.append((cur - prev) / abs(prev))
    return out


def realized_vol(series: list[float], window: int = 20) -> float | None:
    """Annualised close-to-close volatility over the trailing window, in %."""
    rets = daily_returns(series)[-window:]
    if len(rets) < max(5, window // 2):
        return None
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1) if len(rets) > 1 else 0.0
    return math.sqrt(var) * math.sqrt(TRADING_DAYS_PER_YEAR) * 100.0


def move_zscore(series: list[float], lookback: int = 60) -> float | None:
    """How unusual was the latest 1-day return vs the trailing distribution."""
    rets = daily_returns(series)
    if len(rets) < 10:
        return None
    last = rets[-1]
    hist = rets[-(lookback + 1):-1] or rets[:-1]
    if len(hist) < 5:
        return None
    mean = sum(hist) / len(hist)
    var = sum((r - mean) ** 2 for r in hist) / (len(hist) - 1)
    std = math.sqrt(var)
    if std == 0:
        return None
    return (last - mean) / std


def _align_tail(a: list[float], b: list[float], window: int) -> tuple[list[float], list[float]]:
    n = min(len(a), len(b), window)
    return a[-n:], b[-n:]


def correlation(series_a: list[float], series_b: list[float], window: int = 20) -> float | None:
    """Pearson correlation of daily returns over the trailing window.

    The two series are aligned from the end; callers should pass series
    sampled on the same calendar (daily closes).
    """
    ra, rb = daily_returns(series_a), daily_returns(series_b)
    ra, rb = _align_tail(ra, rb, window)
    if len(ra) < 5 or len(ra) != len(rb):
        return None
    mean_a = sum(ra) / len(ra)
    mean_b = sum(rb) / len(rb)
    cov = sum((x - mean_a) * (y - mean_b) for x, y in zip(ra, rb))
    var_a = sum((x - mean_a) ** 2 for x in ra)
    var_b = sum((y - mean_b) ** 2 for y in rb)
    if var_a == 0 or var_b == 0:
        return None
    return cov / math.sqrt(var_a * var_b)


def atr_from_ohlc(
    highs: list[float], lows: list[float], closes: list[float], period: int = 14
) -> float | None:
    """Wilder-style ATR (simple mean of true ranges over the period)."""
    n = min(len(highs), len(lows), len(closes))
    if n < period + 1:
        return None
    trs: list[float] = []
    for i in range(n - period, n):
        tr = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )
        trs.append(tr)
    return sum(trs) / len(trs) if trs else None


def high_low(series: list[float], window: int = 252) -> tuple[float, float] | None:
    tail = series[-window:]
    if not tail:
        return None
    return max(tail), min(tail)
