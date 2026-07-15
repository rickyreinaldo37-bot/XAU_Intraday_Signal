from app.analysis.indicators import atr, ema, last_value, macd, rsi
from tests.conftest import candle


def test_ema_hand_computed():
    series = ema([1.0, 2.0, 3.0, 4.0, 5.0], period=3)
    assert series[0] is None and series[1] is None
    assert series[2] == 2.0  # SMA seed
    assert series[3] == 3.0  # 4*0.5 + 2*0.5
    assert series[4] == 4.0  # 5*0.5 + 3*0.5


def test_ema_too_short_returns_none():
    assert ema([1.0, 2.0], period=5) == [None, None]


def test_rsi_extremes():
    rising = [float(i) for i in range(1, 20)]
    falling = [float(20 - i) for i in range(1, 20)]
    assert last_value(rsi(rising, 14)) == 100.0
    assert last_value(rsi(falling, 14)) == 0.0


def test_rsi_bounds_and_alignment():
    values = [100 + ((-1) ** i) * (i % 5) * 0.8 for i in range(60)]
    series = rsi(values, 14)
    assert len(series) == len(values)
    assert all(v is None for v in series[:14])
    assert all(0.0 <= v <= 100.0 for v in series[14:])


def test_atr_hand_computed_period_2():
    candles = [
        candle(0, 11, 12, 10, 11),
        candle(1, 11, 13, 11, 12),  # TR = max(2, |13-11|, |11-11|) = 2
        candle(2, 12, 14, 12, 13),  # TR = max(2, |14-12|, |12-12|) = 2
        candle(3, 13, 15, 11, 12),  # TR = max(4, |15-13|, |11-13|) = 4
    ]
    series = atr(candles, period=2)
    assert series[:2] == [None, None]
    assert series[2] == 2.0  # seed = (2 + 2) / 2
    assert series[3] == 3.0  # Wilder: (2*1 + 4)/2


def test_macd_is_ema_difference():
    values = [100 + i * 0.3 + ((-1) ** i) for i in range(80)]
    line, signal, hist = macd(values)
    fast = ema(values, 12)
    slow = ema(values, 26)
    idx = 60
    assert line[idx] is not None
    assert abs(line[idx] - (fast[idx] - slow[idx])) < 1e-9
    assert abs(hist[idx] - (line[idx] - signal[idx])) < 1e-9


def test_last_value():
    assert last_value([None, 1.0, None]) == 1.0
    assert last_value([None, None]) is None
