"""Trade planner: derive a concrete plan skeleton from the current signal.

Pure logic (unit-tested): given bias/confidence, price, ATR, S/R levels and
risk settings, propose entry, stop, targets, R:R and position size.

XAU/USD sizing: 1.00 lot = 100 oz, so $1 of price movement = $100 per lot.
"""
from __future__ import annotations

from app.schemas.analysis import TechnicalSummary
from app.schemas.planner import PlanSuggestion
from app.schemas.signal import SignalResult

USD_PER_POINT_PER_LOT = 100.0
MIN_RR = 1.5


def suggest_plan(
    signal: SignalResult,
    technical: TechnicalSummary,
    account_size: float,
    risk_percent: float,
    confidence_threshold: float,
) -> PlanSuggestion:
    rationale: list[str] = []
    atr = technical.indicators.atr or 0.0
    price = technical.last_price

    if signal.bias == "neutral" or signal.confidence < confidence_threshold:
        rationale.append(
            f"Signal is {signal.bias} at {signal.confidence:.0f}/100 confidence "
            f"(threshold {confidence_threshold:.0f}) - no edge, stay flat."
        )
        if signal.warnings:
            rationale.append(f"Also note: {signal.warnings[0]}")
        return PlanSuggestion(
            stance="stand_aside",
            rationale=rationale,
            bias=signal.bias,
            confidence=signal.confidence,
        )

    direction = "long" if signal.bias == "bullish" else "short"
    supports = sorted(
        (l for l in technical.levels if l.kind == "support"), key=lambda l: l.price, reverse=True
    )
    resistances = sorted(
        (l for l in technical.levels if l.kind == "resistance"), key=lambda l: l.price
    )

    entry = price
    if direction == "long":
        zone = next(
            (b for b in technical.order_blocks if b.kind == "bullish" and b.top < price), None
        )
        if zone is not None and (price - zone.top) <= 1.5 * atr:
            entry = round((zone.top + zone.bottom) / 2, 2)
            rationale.append(f"Entry at the midpoint of the bullish order block {zone.bottom:.2f}-{zone.top:.2f}")
        else:
            rationale.append("Entry at market (no nearby demand zone for a pullback)")
        stop_base = supports[0].price if supports else entry - 2 * atr
        stop = round(min(stop_base, entry) - 0.5 * atr, 2)
        rationale.append(
            f"Stop below {'support ' + format(stop_base, '.2f') if supports else 'recent range'}"
            f" with 0.5x ATR buffer"
        )
        tp1 = resistances[0].price if resistances else entry + 2 * atr
        risk_per_unit = entry - stop
        if risk_per_unit <= 0:
            return _degenerate(signal, "Stop calculation collapsed (support above entry)")
        if (tp1 - entry) / risk_per_unit < MIN_RR:
            tp1 = round(entry + MIN_RR * risk_per_unit, 2)
            rationale.append(f"Nearest resistance too close - TP1 extended to {MIN_RR}R")
        else:
            rationale.append(f"TP1 at nearest resistance {tp1:.2f}")
        tp2 = round(entry + 2 * (tp1 - entry), 2) if resistances else round(entry + 3 * risk_per_unit, 2)
    else:
        zone = next(
            (b for b in technical.order_blocks if b.kind == "bearish" and b.bottom > price), None
        )
        if zone is not None and (zone.bottom - price) <= 1.5 * atr:
            entry = round((zone.top + zone.bottom) / 2, 2)
            rationale.append(f"Entry at the midpoint of the bearish order block {zone.bottom:.2f}-{zone.top:.2f}")
        else:
            rationale.append("Entry at market (no nearby supply zone for a pullback)")
        stop_base = resistances[0].price if resistances else entry + 2 * atr
        stop = round(max(stop_base, entry) + 0.5 * atr, 2)
        rationale.append(
            f"Stop above {'resistance ' + format(stop_base, '.2f') if resistances else 'recent range'}"
            f" with 0.5x ATR buffer"
        )
        tp1 = supports[0].price if supports else entry - 2 * atr
        risk_per_unit = stop - entry
        if risk_per_unit <= 0:
            return _degenerate(signal, "Stop calculation collapsed (resistance below entry)")
        if (entry - tp1) / risk_per_unit < MIN_RR:
            tp1 = round(entry - MIN_RR * risk_per_unit, 2)
            rationale.append(f"Nearest support too close - TP1 extended to {MIN_RR}R")
        else:
            rationale.append(f"TP1 at nearest support {tp1:.2f}")
        tp2 = round(entry - 2 * abs(entry - tp1), 2) if supports else round(entry - 3 * risk_per_unit, 2)

    risk_amount = round(account_size * risk_percent / 100.0, 2)
    size_lots = round(risk_amount / (risk_per_unit * USD_PER_POINT_PER_LOT), 2)
    rr = round(abs(tp1 - entry) / risk_per_unit, 2)
    rationale.append(
        f"Risking {risk_percent:.1f}% (${risk_amount:.0f}) -> {size_lots:.2f} lots "
        f"at {risk_per_unit:.2f} points of risk"
    )
    if signal.warnings:
        rationale.append(f"Caution: {signal.warnings[0]}")

    return PlanSuggestion(
        stance=direction,
        entry=round(entry, 2),
        stop_loss=round(stop, 2),
        take_profit_1=round(tp1, 2),
        take_profit_2=tp2,
        rr_ratio=rr,
        size_lots=size_lots,
        risk_amount=risk_amount,
        rationale=rationale,
        bias=signal.bias,
        confidence=signal.confidence,
    )


def _degenerate(signal: SignalResult, reason: str) -> PlanSuggestion:
    return PlanSuggestion(
        stance="stand_aside",
        rationale=[reason, "Structure does not currently offer a clean risk placement."],
        bias=signal.bias,
        confidence=signal.confidence,
    )
