from app.analysis.engine import analyze
from app.analysis.swings import find_swings
from app.analysis.trend import assess_trend
from tests.conftest import rising_zigzag


def test_uptrend_detected():
    candles = rising_zigzag(200, slope=0.5, amplitude=3.0)
    swings = find_swings(candles)
    trend = assess_trend(candles, swings)
    assert trend.direction == "up"
    assert trend.structure == "HH/HL"
    assert trend.strength > 0.5
    assert trend.evidence


def test_downtrend_detected():
    candles = rising_zigzag(200, slope=-0.5, amplitude=3.0)
    swings = find_swings(candles)
    trend = assess_trend(candles, swings)
    assert trend.direction == "down"
    assert trend.structure == "LH/LL"


def test_engine_produces_full_summary():
    candles = rising_zigzag(240)
    summary = analyze(candles, "15m")
    assert summary.timeframe == "15m"
    assert summary.last_price == candles[-1].close
    assert summary.as_of_ts == candles[-1].ts
    assert summary.trend.direction == "up"
    assert summary.indicators.rsi is not None
    assert summary.indicators.atr is not None and summary.indicators.atr > 0
    assert summary.indicators.ema_fast is not None
    assert len(summary.swings) <= 20
    # all levels classified relative to the last price
    for level in summary.levels:
        if level.kind == "resistance":
            assert level.price > summary.last_price
        else:
            assert level.price < summary.last_price


def test_engine_rejects_short_series():
    import pytest

    with pytest.raises(ValueError):
        analyze(rising_zigzag(30), "15m")
