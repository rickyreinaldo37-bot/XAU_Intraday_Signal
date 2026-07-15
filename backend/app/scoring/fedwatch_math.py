"""CME FedWatch-style probability math from 30-day Fed Funds futures.

The futures contract settles at 100 minus the monthly *average* effective
fed funds rate. For a meeting on day `d` of a month with `n` days:

    implied_avg = r_pre * (d / n) + r_post * ((n - d) / n)

Solving for the implied post-meeting rate and comparing it against the
pre-meeting rate gives the expected move; probabilities are distributed
across the two adjacent 25bp outcomes (standard FedWatch assumption).
"""
from __future__ import annotations

from calendar import monthrange
from datetime import date


def implied_rate_from_price(price: float) -> float:
    return 100.0 - price


def solve_post_meeting_rate(
    implied_month_avg: float, r_pre: float, meeting: date
) -> float | None:
    n = monthrange(meeting.year, meeting.month)[1]
    d = meeting.day
    post_days = n - d
    if post_days <= 0:
        return None  # meeting on the last day: contract carries no signal
    return (implied_month_avg - r_pre * d / n) * n / post_days


def move_probabilities(expected_move_bps: float) -> dict[str, float]:
    """Distribute probability across the two adjacent 25bp outcomes.

    E.g. expected -10bp -> 40% chance of -25bp, 60% chance of hold.
    """
    step = 25.0
    lower = int((expected_move_bps // step) * step)  # floor to multiple of 25
    upper = lower + int(step)
    frac = (expected_move_bps - lower) / step  # 0..1 weight toward upper
    probs = {str(lower): round(1.0 - frac, 4), str(upper): round(frac, 4)}
    return {k: v for k, v in probs.items() if v > 0.005}


def expected_move_from_probabilities(probabilities: dict[str, float]) -> float:
    total = sum(probabilities.values())
    if total <= 0:
        return 0.0
    return sum(int(k) * v for k, v in probabilities.items()) / total


def next_meeting(meetings: list[date], today: date) -> date | None:
    for m in meetings:
        if m >= today:
            return m
    return None


CME_MONTH_CODES = {
    1: "F", 2: "G", 3: "H", 4: "J", 5: "K", 6: "M",
    7: "N", 8: "Q", 9: "U", 10: "V", 11: "X", 12: "Z",
}


def zq_symbol_for(meeting: date) -> str:
    """Yahoo Finance symbol for the 30-day Fed Funds future of a month."""
    return f"ZQ{CME_MONTH_CODES[meeting.month]}{meeting.year % 100:02d}.CBT"
