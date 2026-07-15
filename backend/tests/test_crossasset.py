from __future__ import annotations

import math

from app.analysis.crossasset import (
    abs_change,
    atr_from_ohlc,
    correlation,
    daily_returns,
    high_low,
    move_zscore,
    pct_change,
    realized_vol,
)


def test_pct_change_basic():
    assert pct_change([100.0, 110.0]) == 10.0
    assert pct_change([100.0, 90.0]) == -10.0
    assert pct_change([100.0, 105.0, 110.0], periods=2) == 10.0


def test_pct_change_insufficient_data():
    assert pct_change([100.0]) is None
    assert pct_change([100.0, 105.0], periods=5) is None
    assert pct_change([0.0, 5.0]) is None  # zero base


def test_abs_change():
    assert abs_change([4.20, 4.35]) == 0.15000000000000036 or math.isclose(
        abs_change([4.20, 4.35]), 0.15
    )
    assert abs_change([1.0], 1) is None


def test_daily_returns():
    assert daily_returns([100.0, 110.0, 99.0]) == [0.1, -0.1]


def test_realized_vol_flat_series_is_zero():
    series = [100.0] * 40
    assert realized_vol(series, 20) == 0.0


def test_realized_vol_scales_with_moves():
    calm = [100.0 * (1.001 ** i) for i in range(40)]
    wild = []
    p = 100.0
    for i in range(40):
        p *= 1.03 if i % 2 == 0 else 0.97
        wild.append(p)
    v_calm = realized_vol(calm, 20)
    v_wild = realized_vol(wild, 20)
    assert v_calm is not None and v_wild is not None
    assert v_wild > v_calm * 5


def test_move_zscore_flags_outlier():
    series = [100.0]
    for _ in range(60):
        series.append(series[-1] * 1.001)
    series.append(series[-1] * 1.05)  # 5% jump after a calm tape
    z = move_zscore(series, 60)
    assert z is not None and z > 3


def test_move_zscore_needs_history():
    assert move_zscore([100.0, 101.0], 60) is None


def test_correlation_perfect_positive_and_negative():
    a = [100.0]
    b = [50.0]
    c = [200.0]
    steps = [0.01, -0.02, 0.015, 0.005, -0.01, 0.02, -0.005, 0.01, -0.015, 0.01]
    for s in steps:
        a.append(a[-1] * (1 + s))
        b.append(b[-1] * (1 + s))      # same returns -> corr +1
        c.append(c[-1] * (1 - s))      # mirrored returns -> corr ~-1
    corr_ab = correlation(a, b, window=10)
    corr_ac = correlation(a, c, window=10)
    assert corr_ab is not None and math.isclose(corr_ab, 1.0, abs_tol=1e-9)
    assert corr_ac is not None and corr_ac < -0.99


def test_correlation_insufficient():
    assert correlation([1.0, 2.0], [1.0, 2.0], window=20) is None


def test_atr_from_ohlc():
    highs = [102.0] * 20
    lows = [98.0] * 20
    closes = [100.0] * 20
    atr = atr_from_ohlc(highs, lows, closes, period=14)
    assert atr is not None and math.isclose(atr, 4.0)


def test_atr_insufficient():
    assert atr_from_ohlc([1.0], [0.5], [0.7], 14) is None


def test_high_low():
    series = [10.0, 30.0, 20.0]
    assert high_low(series, 252) == (30.0, 10.0)
    assert high_low([], 252) is None
