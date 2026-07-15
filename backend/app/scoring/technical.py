"""Technical pillar: turn a TechnicalSummary into a -100..+100 score."""
from __future__ import annotations

from app.schemas.analysis import TechnicalSummary
from app.schemas.signal import PillarScore


def score_technical(summary: TechnicalSummary) -> PillarScore:
    evidence: list[str] = []
    score = 0.0

    # 1) Trend (max +-40)
    trend = summary.trend
    if trend.direction == "up":
        score += 40.0 * max(trend.strength, 0.5)
        evidence.append(f"{summary.timeframe} trend is up ({trend.structure})")
    elif trend.direction == "down":
        score -= 40.0 * max(trend.strength, 0.5)
        evidence.append(f"{summary.timeframe} trend is down ({trend.structure})")
    else:
        evidence.append(f"{summary.timeframe} trend is sideways")
    evidence.extend(trend.evidence[:2])

    # 2) Latest structure event (max +-25)
    if summary.structure_events:
        last_event = summary.structure_events[-1]
        sign = 1.0 if last_event.direction == "bullish" else -1.0
        magnitude = 25.0 if last_event.kind == "CHoCH" else 18.0
        score += sign * magnitude
        evidence.append(
            f"Last structure event: {last_event.direction} {last_event.kind} "
            f"through {last_event.price:.2f}"
        )

    # 3) Momentum (max +-20)
    ind = summary.indicators
    if ind.rsi is not None:
        rsi_tilt = (ind.rsi - 50.0) / 50.0  # -1..+1
        score += 12.0 * max(-1.0, min(1.0, rsi_tilt))
        if ind.rsi >= 70:
            evidence.append(f"RSI {ind.rsi:.0f}: strong momentum but overbought risk")
        elif ind.rsi <= 30:
            evidence.append(f"RSI {ind.rsi:.0f}: weak momentum but oversold bounce risk")
        else:
            evidence.append(f"RSI at {ind.rsi:.0f}")
    if ind.macd_hist is not None:
        score += 8.0 if ind.macd_hist > 0 else -8.0
        evidence.append(f"MACD histogram {'positive' if ind.macd_hist > 0 else 'negative'}")

    # 4) Location vs. unmitigated zones (max +-15)
    price = summary.last_price
    active_obs = [b for b in summary.order_blocks if not b.invalidated]
    inside_bullish = any(b.kind == "bullish" and b.bottom <= price <= b.top for b in active_obs)
    inside_bearish = any(b.kind == "bearish" and b.bottom <= price <= b.top for b in active_obs)
    if inside_bullish and not inside_bearish:
        score += 15.0
        evidence.append("Price is reacting inside a bullish order block (demand zone)")
    elif inside_bearish and not inside_bullish:
        score -= 15.0
        evidence.append("Price is reacting inside a bearish order block (supply zone)")
    else:
        open_fvgs = summary.fvgs
        below = [g for g in open_fvgs if g.kind == "bullish" and g.top < price]
        above = [g for g in open_fvgs if g.kind == "bearish" and g.bottom > price]
        if below:
            evidence.append(f"Unfilled bullish FVG below at {below[-1].bottom:.2f}-{below[-1].top:.2f}")
        if above:
            evidence.append(f"Unfilled bearish FVG above at {above[-1].bottom:.2f}-{above[-1].top:.2f}")

    score = max(-100.0, min(100.0, score))
    return PillarScore(
        name="technical",
        score=round(score, 1),
        weight=0.0,  # filled in by fusion
        coverage=1.0,
        evidence=evidence,
    )
