from datetime import date

import pytest

from app.scoring.fedwatch_math import (
    expected_move_from_probabilities,
    implied_rate_from_price,
    move_probabilities,
    next_meeting,
    solve_post_meeting_rate,
    zq_symbol_for,
)


def test_implied_rate_from_price():
    assert implied_rate_from_price(96.4) == pytest.approx(3.6)


def test_solve_post_meeting_rate_round_trip():
    # July 2026: 31 days, decision on the 29th, pre-meeting rate 3.625%.
    # If the true post-meeting rate is 3.375% (25bp cut), the month average is
    # 3.625*(29/31) + 3.375*(2/31); solving must recover 3.375.
    meeting = date(2026, 7, 29)
    r_pre = 3.625
    implied_avg = r_pre * 29 / 31 + 3.375 * 2 / 31
    solved = solve_post_meeting_rate(implied_avg, r_pre, meeting)
    assert abs(solved - 3.375) < 1e-9


def test_solve_post_meeting_rate_meeting_on_last_day():
    assert solve_post_meeting_rate(3.6, 3.625, date(2026, 7, 31)) is None


def test_move_probabilities_two_adjacent_buckets():
    probs = move_probabilities(-10.0)
    assert probs == {"-25": 0.4, "0": 0.6}
    assert abs(expected_move_from_probabilities(probs) - (-10.0)) < 1e-9


def test_move_probabilities_exact_moves():
    assert move_probabilities(0.0) == {"0": 1.0}
    assert move_probabilities(-25.0) == {"-25": 1.0}
    assert move_probabilities(30.0) == {"25": 0.8, "50": 0.2}


def test_next_meeting_selection():
    meetings = [date(2026, 6, 17), date(2026, 7, 29), date(2026, 9, 16)]
    assert next_meeting(meetings, date(2026, 7, 15)) == date(2026, 7, 29)
    assert next_meeting(meetings, date(2026, 7, 29)) == date(2026, 7, 29)
    assert next_meeting(meetings, date(2026, 12, 1)) is None


def test_zq_symbol():
    assert zq_symbol_for(date(2026, 7, 29)) == "ZQN26.CBT"
    assert zq_symbol_for(date(2026, 12, 9)) == "ZQZ26.CBT"
    assert zq_symbol_for(date(2027, 1, 27)) == "ZQF27.CBT"
