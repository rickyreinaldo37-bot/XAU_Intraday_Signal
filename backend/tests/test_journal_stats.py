from app.db.models import JournalEntry
from app.services.journal_stats import compute_pnl_and_r, compute_stats


def _entry(direction: str, entry: float, exit: float | None, stop: float | None,
           lots: float | None) -> JournalEntry:
    return JournalEntry(
        direction=direction, entry=entry, exit=exit, stop_loss=stop, size_lots=lots,
    )


def test_pnl_and_r_long_winner():
    pnl, r = compute_pnl_and_r(_entry("long", 2400.0, 2410.0, 2395.0, 0.1))
    assert pnl == 100.0  # 10 points * 0.1 lots * $100
    assert r == 2.0  # 10 points gained / 5 points risked


def test_pnl_and_r_short_loser():
    pnl, r = compute_pnl_and_r(_entry("short", 2400.0, 2405.0, 2410.0, 0.2))
    assert pnl == -100.0
    assert r == -0.5


def test_open_trade_has_no_pnl():
    assert compute_pnl_and_r(_entry("long", 2400.0, None, 2395.0, 0.1)) == (None, None)


def test_stats_aggregation():
    entries = [
        _entry("long", 2400.0, 2410.0, 2395.0, 0.1),   # +$100, +2R
        _entry("short", 2400.0, 2405.0, 2410.0, 0.2),  # -$100, -0.5R
        _entry("long", 2380.0, None, 2370.0, 0.1),     # open
    ]
    stats = compute_stats(entries)
    assert stats.total_trades == 3
    assert stats.closed_trades == 2
    assert stats.wins == 1 and stats.losses == 1
    assert stats.win_rate == 50.0
    assert stats.total_pnl == 0.0
    assert stats.avg_r == 0.75
    assert stats.profit_factor == 1.0
    assert stats.equity_curve_r == [2.0, 1.5]
    assert stats.max_drawdown_r == 0.5


def test_stats_empty():
    stats = compute_stats([])
    assert stats.total_trades == 0
    assert stats.win_rate is None
    assert stats.profit_factor is None
    assert stats.equity_curve_r == []
