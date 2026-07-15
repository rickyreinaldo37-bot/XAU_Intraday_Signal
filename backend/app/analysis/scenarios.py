"""Deterministic base/bull/bear scenario construction for the daily outlook.

Probabilities are derived from the composite signal score; price bands are
anchored on daily ATR and the technical S/R map. The LLM must repeat these
verbatim - it never invents its own probabilities.
"""
from __future__ import annotations

from app.schemas.outlook import Scenario


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def build_scenarios(
    spot: float,
    atr: float | None,
    supports: list[float],
    resistances: list[float],
    signal_score: float,
    event_risk: bool,
) -> list[Scenario]:
    """Three scenarios for the next ~24h.

    - `signal_score` in [-100, 100] tilts probability mass bull/bear.
    - `event_risk` (a high-impact release within ~24h) moves mass from the
      base case into both tails: event days are breakout days.
    """
    atr_eff = atr if atr and atr > 0 else spot * 0.015

    tilt = _clamp(signal_score / 100.0, -1.0, 1.0)
    p_bull = 0.25 + 0.20 * tilt
    p_bear = 0.25 - 0.20 * tilt
    if event_risk:
        p_bull += 0.05
        p_bear += 0.05
    p_bull = round(_clamp(p_bull, 0.05, 0.60), 2)
    p_bear = round(_clamp(p_bear, 0.05, 0.60), 2)
    p_base = round(1.0 - p_bull - p_bear, 2)

    sups_below = sorted((s for s in supports if s < spot), reverse=True)
    res_above = sorted(r for r in resistances if r > spot)
    sup_is_chart = bool(sups_below)
    res_is_chart = bool(res_above)
    nearest_sup = sups_below[0] if sups_below else spot - 1.6 * atr_eff
    next_sup = sups_below[1] if len(sups_below) > 1 else spot - 2.8 * atr_eff
    nearest_res = res_above[0] if res_above else spot + 1.6 * atr_eff
    next_res = res_above[1] if len(res_above) > 1 else spot + 2.8 * atr_eff
    sup_desc = f"{nearest_sup:,.0f} support" if sup_is_chart else (
        f"the ATR-implied floor near {nearest_sup:,.0f}"
    )
    res_desc = f"{nearest_res:,.0f} resistance" if res_is_chart else (
        f"the ATR-implied cap near {nearest_res:,.0f}"
    )

    base_low = max(nearest_sup, spot - 1.1 * atr_eff)
    base_high = min(nearest_res, spot + 1.1 * atr_eff)
    if base_low >= base_high:  # degenerate S/R map - fall back to pure ATR band
        base_low, base_high = spot - 1.1 * atr_eff, spot + 1.1 * atr_eff

    bull_low = min(nearest_res, spot + 0.8 * atr_eff)
    bull_high = max(next_res, spot + 2.4 * atr_eff)
    bear_high = max(nearest_sup, spot - 0.8 * atr_eff)
    bear_low = min(next_sup, spot - 2.4 * atr_eff)

    base = Scenario(
        name="Base",
        probability=p_base,
        price_low=round(base_low, 0),
        price_high=round(base_high, 0),
        drivers=[
            "No fresh macro catalyst; positioning digests recent moves",
            f"Range framed by {sup_desc} and {res_desc}",
        ],
        invalidation=None,
    )
    bull = Scenario(
        name="Bull",
        probability=p_bull,
        price_low=round(bull_low, 0),
        price_high=round(bull_high, 0),
        drivers=[
            "Dovish repricing of the Fed path / lower real yields",
            "Escalation in geopolitical risk driving safe-haven demand",
            f"Acceptance above {res_desc}",
        ],
        invalidation=f"Failure at {nearest_res:,.0f} and a close back below {base_low:,.0f}",
    )
    bear = Scenario(
        name="Bear",
        probability=p_bear,
        price_low=round(bear_low, 0),
        price_high=round(bear_high, 0),
        drivers=[
            "Hawkish surprise / higher real yields and a firmer USD",
            "De-escalation headlines compressing the risk premium",
            f"Loss of {sup_desc}",
        ],
        invalidation=f"Reclaim of {nearest_sup:,.0f} and a close back above {base_high:,.0f}",
    )
    return [base, bull, bear]
