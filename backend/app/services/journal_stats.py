"""Journal analytics: win rate, expectancy, profit factor, drawdown."""
from __future__ import annotations

from app.db.models import JournalEntry
from app.schemas.journal import JournalStats

XAU_USD_PER_POINT_PER_LOT = 100.0


def compute_pnl_and_r(entry: JournalEntry) -> tuple[float | None, float | None]:
    """PnL in account currency and R multiple for a (possibly open) trade."""
    if entry.exit is None:
        return None, None
    direction = 1.0 if entry.direction == "long" else -1.0
    points = (entry.exit - entry.entry) * direction
    pnl = points * (entry.size_lots or 0.0) * XAU_USD_PER_POINT_PER_LOT
    r_multiple: float | None = None
    if entry.stop_loss is not None:
        risk_points = (entry.entry - entry.stop_loss) * direction
        if risk_points > 0:
            r_multiple = round(points / risk_points, 3)
    return round(pnl, 2), r_multiple


def compute_stats(entries: list[JournalEntry]) -> JournalStats:
    closed = [e for e in entries if e.exit is not None]
    pnls: list[float] = []
    rs: list[float] = []
    for e in closed:
        pnl, r = compute_pnl_and_r(e)
        if pnl is not None:
            pnls.append(pnl)
        if r is not None:
            rs.append(r)

    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    gross_win = sum(wins)
    gross_loss = -sum(losses)

    equity: list[float] = []
    running = 0.0
    peak = 0.0
    max_dd = 0.0
    for r in rs:
        running += r
        equity.append(round(running, 3))
        peak = max(peak, running)
        max_dd = max(max_dd, peak - running)

    return JournalStats(
        total_trades=len(entries),
        closed_trades=len(closed),
        wins=len(wins),
        losses=len(losses),
        win_rate=round(len(wins) / len(pnls) * 100.0, 1) if pnls else None,
        total_pnl=round(sum(pnls), 2),
        avg_r=round(sum(rs) / len(rs), 3) if rs else None,
        expectancy_r=round(sum(rs) / len(rs), 3) if rs else None,
        profit_factor=round(gross_win / gross_loss, 2) if gross_loss > 0 else None,
        max_drawdown_r=round(max_dd, 3) if rs else None,
        equity_curve_r=equity,
    )
