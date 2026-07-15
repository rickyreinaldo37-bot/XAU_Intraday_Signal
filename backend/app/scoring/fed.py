"""Fed pillar: rate expectations -> gold bias.

Expected easing (negative expected move in bps) is bullish for gold;
expected tightening is bearish. Sensitivity: 25bp of priced-in cut ~ +50.
"""
from __future__ import annotations

from app.schemas.fedwatch import FedWatchOutlook
from app.schemas.signal import PillarScore

_BPS_TO_SCORE = -2.0  # -25 bps expected -> +50 score


def score_fed(outlook: FedWatchOutlook | None) -> PillarScore:
    if outlook is None or not outlook.probabilities:
        return PillarScore(
            name="fed",
            score=0.0,
            weight=0.0,
            coverage=0.0,
            evidence=["No rate-probability data available"],
        )

    expected = outlook.expected_move_bps
    score = max(-100.0, min(100.0, expected * _BPS_TO_SCORE))

    top = sorted(outlook.probabilities.items(), key=lambda kv: kv[1], reverse=True)
    top_desc = ", ".join(f"{_move_label(k)}: {v * 100.0:.0f}%" for k, v in top[:3])
    evidence = [
        f"Next FOMC decision {outlook.meeting_date} ({outlook.days_to_meeting}d away)",
        f"Market-implied odds - {top_desc}",
        f"Expected move {expected:+.1f} bps vs current target {outlook.current_target_range}",
    ]
    if expected < -5:
        evidence.append("Easing priced in -> supportive for gold")
    elif expected > 5:
        evidence.append("Tightening priced in -> headwind for gold")
    else:
        evidence.append("Rates expected on hold -> neutral for gold")

    coverage = 1.0 if outlook.source not in ("fixture",) else 0.3
    return PillarScore(
        name="fed",
        score=round(score, 1),
        weight=0.0,
        coverage=coverage,
        evidence=evidence,
    )


def _move_label(bps_key: str) -> str:
    try:
        bps = int(bps_key)
    except ValueError:
        return bps_key
    if bps == 0:
        return "hold"
    return f"{'cut' if bps < 0 else 'hike'} {abs(bps)}bp"
