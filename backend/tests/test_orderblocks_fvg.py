from app.analysis.fvg import detect_fvgs
from app.analysis.orderblocks import detect_order_blocks
from tests.conftest import candle


def _flat(i: int):
    return candle(i, 100.0, 101.0, 99.0, 100.0)


def test_bullish_order_block_detected_and_mitigated():
    candles = [
        _flat(0), _flat(1), _flat(2), _flat(3), _flat(4),
        candle(5, 100.5, 101.0, 99.0, 99.5),     # bearish candle -> OB candidate
        candle(6, 99.5, 103.0, 99.4, 102.8),     # impulse: 103 - 101 = 2 >= 1.5*ATR(=1)
        candle(7, 102.8, 103.2, 101.5, 102.0),
        candle(8, 102.0, 103.0, 101.5, 102.5),
        candle(9, 102.5, 102.6, 100.5, 101.0),   # dips into zone top (101) -> mitigated
    ]
    atr_series: list[float | None] = [1.0] * len(candles)
    blocks = detect_order_blocks(candles, atr_series, impulse_atr=1.5, impulse_window=3)
    assert len(blocks) == 1
    block = blocks[0]
    assert block.kind == "bullish"
    assert block.index == 5
    assert block.top == 101.0 and block.bottom == 99.0
    assert block.mitigated is True
    assert block.invalidated is False


def test_invalidated_order_block_is_dropped():
    candles = [
        _flat(0), _flat(1), _flat(2), _flat(3), _flat(4),
        candle(5, 100.5, 101.0, 99.0, 99.5),
        candle(6, 99.5, 103.0, 99.4, 102.8),
        candle(7, 102.8, 103.2, 101.5, 102.0),
        candle(8, 102.0, 103.0, 101.5, 102.5),
        candle(9, 102.5, 102.6, 98.0, 98.5),  # closes below zone bottom (99)
    ]
    atr_series: list[float | None] = [1.0] * len(candles)
    blocks = detect_order_blocks(candles, atr_series, impulse_atr=1.5, impulse_window=3)
    # The bullish block from idx5 is invalidated and dropped. (The sharp drop
    # at idx9 legitimately registers a *bearish* block at idx8 - that's fine.)
    assert not any(b.kind == "bullish" for b in blocks)


def test_bearish_order_block_detected():
    candles = [
        _flat(0), _flat(1), _flat(2), _flat(3), _flat(4),
        candle(5, 99.5, 101.0, 99.0, 100.5),     # bullish candle -> OB candidate
        candle(6, 100.5, 100.6, 97.0, 97.2),     # impulse down: 99 - 97 = 2 >= 1.5
        candle(7, 97.2, 97.5, 96.5, 97.0),
        candle(8, 97.0, 97.4, 96.0, 96.5),
    ]
    atr_series: list[float | None] = [1.0] * len(candles)
    blocks = detect_order_blocks(candles, atr_series, impulse_atr=1.5, impulse_window=3)
    assert [b.kind for b in blocks] == ["bearish"]
    assert blocks[0].index == 5


def test_no_blocks_without_atr():
    candles = [_flat(i) for i in range(10)]
    assert detect_order_blocks(candles, [None] * 10) == []


def test_bullish_fvg_detection_and_fill():
    candles = [
        candle(0, 99.5, 100.0, 99.0, 99.8),
        candle(1, 99.8, 103.0, 99.7, 102.8),   # strong middle candle
        candle(2, 102.8, 104.0, 102.0, 103.5),  # low 102 > high[0] 100 -> gap [100,102]
        candle(3, 103.5, 104.0, 102.5, 103.0),
    ]
    gaps = detect_fvgs(candles, min_size=0.5)
    assert len(gaps) == 1
    gap = gaps[0]
    assert gap.kind == "bullish"
    assert gap.bottom == 100.0 and gap.top == 102.0
    assert gap.filled is False

    filled_candles = candles + [candle(4, 103.0, 103.2, 99.5, 100.2)]  # trades through 100
    gaps2 = detect_fvgs(filled_candles, min_size=0.5)
    assert gaps2 == []  # fully filled gaps are dropped


def test_bearish_fvg_detection():
    candles = [
        candle(0, 100.2, 101.0, 100.0, 100.4),
        candle(1, 100.4, 100.5, 97.5, 97.8),
        candle(2, 97.8, 98.0, 97.0, 97.4),  # high 98 < low[0] 100 -> gap [98,100]
        candle(3, 97.4, 97.9, 96.8, 97.0),
    ]
    gaps = detect_fvgs(candles, min_size=0.5)
    assert [g.kind for g in gaps] == ["bearish"]
    assert gaps[0].top == 100.0 and gaps[0].bottom == 98.0
