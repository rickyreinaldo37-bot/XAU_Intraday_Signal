from app.analysis.structure import detect_structure_events
from app.analysis.swings import find_swings
from tests.conftest import candles_from_hlc


def _scenario():
    """Rally to 110 (swing high at idx5), drop to 92 (swing low at idx10),
    breakout close above 110 at idx16 (BOS bullish), collapse closing below
    92 at idx19 (CHoCH bearish)."""
    rows = [
        (100, 98, 99),    # 0
        (102, 100, 101),  # 1
        (104, 102, 103),  # 2
        (106, 104, 105),  # 3
        (108, 106, 107),  # 4
        (110, 107, 108),  # 5  swing high 110
        (108, 104, 105),  # 6
        (106, 102, 103),  # 7
        (104, 100, 101),  # 8
        (100, 96, 97),    # 9
        (98, 92, 94),     # 10 swing low 92
        (99, 94, 96),     # 11
        (102, 96, 100),   # 12
        (105, 98, 103),   # 13
        (108, 100, 106),  # 14
        (109, 104, 108),  # 15
        (113, 107, 112),  # 16 close 112 > 110  -> BOS bullish
        (106, 103, 105),  # 17
        (99, 97, 98),     # 18
        (91, 89, 90),     # 19 close 90 < 92    -> CHoCH bearish
        (89, 87, 88),     # 20
    ]
    return candles_from_hlc(rows)


def test_bos_then_choch():
    candles = _scenario()
    swings = find_swings(candles, left=3, right=3)
    events = detect_structure_events(candles, swings, right=3)
    assert [(e.kind, e.direction, e.index) for e in events] == [
        ("BOS", "bullish", 16),
        ("CHoCH", "bearish", 19),
    ]
    assert events[0].price == 110  # broken swing high
    assert events[1].price == 92  # broken swing low


def test_no_events_without_breaks():
    rows = [(101, 99, 100)] * 30
    candles = candles_from_hlc(rows)
    swings = find_swings(candles)
    assert detect_structure_events(candles, swings) == []
