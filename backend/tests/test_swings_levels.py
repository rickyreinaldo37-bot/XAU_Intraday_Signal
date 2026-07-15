from app.analysis.levels import find_levels
from app.analysis.swings import find_swings
from app.schemas.analysis import SwingPoint
from tests.conftest import candles_from_hlc


def test_find_swings_detects_peak_and_trough():
    #                     0          1          2          3          4
    rows = [(100, 98, 99), (102, 100, 101), (104, 102, 103), (110, 106, 108),
            (104, 102, 103), (102, 100, 101), (100, 90, 92), (102, 96, 100),
            (104, 100, 102), (106, 102, 104), (108, 104, 106)]
    candles = candles_from_hlc(rows)
    swings = find_swings(candles, left=3, right=3)
    kinds = [(s.kind, s.index) for s in swings]
    assert ("high", 3) in kinds  # peak 110 at index 3
    assert ("low", 6) in kinds  # trough 90 at index 6


def test_find_swings_monotonic_has_none():
    rows = [(100 + i, 98 + i, 99 + i) for i in range(15)]
    assert find_swings(candles_from_hlc(rows)) == []


def _swing(price: float, ts: int, kind: str = "high") -> SwingPoint:
    return SwingPoint(index=0, ts=ts, price=price, kind=kind)


def test_levels_cluster_and_classify():
    swings = [
        _swing(95.0, 10, "low"),
        _swing(100.1, 20, "low"),
        _swing(100.3, 30, "low"),
        _swing(105.0, 40, "high"),
    ]
    levels = find_levels(swings, last_price=102.0, tolerance=0.5)
    by_price = {round(l.price, 1): l for l in levels}
    assert by_price[100.2].kind == "support"
    assert by_price[100.2].touches == 2
    assert by_price[100.2].strength == 1.0
    assert by_price[100.2].last_touch_ts == 30
    assert by_price[95.0].kind == "support"
    assert by_price[105.0].kind == "resistance"
    assert by_price[95.0].touches == 1


def test_levels_exclude_price_sitting_on_level():
    swings = [_swing(102.1, 10, "high"), _swing(110.0, 20, "high")]
    levels = find_levels(swings, last_price=102.0, tolerance=0.5)
    assert all(abs(l.price - 102.0) > 0.25 for l in levels)


def test_levels_empty_inputs():
    assert find_levels([], last_price=100.0, tolerance=0.5) == []
    assert find_levels([_swing(100.0, 1)], last_price=99.0, tolerance=0.0) == []
