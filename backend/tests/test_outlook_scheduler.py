from __future__ import annotations

from datetime import datetime, timezone

from app.services.outlook_scheduler import next_run_at


def _dt(y, m, d, hh, mm=0):
    return datetime(y, m, d, hh, mm, tzinfo=timezone.utc)


def test_same_day_when_time_is_ahead():
    # Wednesday 2026-07-15, 05:00 -> run today at 06:30
    now = _dt(2026, 7, 15, 5, 0)
    assert next_run_at(now, 6, 30, True) == _dt(2026, 7, 15, 6, 30)


def test_next_day_when_time_has_passed():
    now = _dt(2026, 7, 15, 7, 0)
    assert next_run_at(now, 6, 30, True) == _dt(2026, 7, 16, 6, 30)


def test_friday_evening_skips_to_monday():
    # Friday 2026-07-17 after publication time -> Monday 2026-07-20
    now = _dt(2026, 7, 17, 12, 0)
    assert next_run_at(now, 6, 30, True) == _dt(2026, 7, 20, 6, 30)


def test_saturday_runs_when_weekends_allowed():
    now = _dt(2026, 7, 17, 12, 0)  # Friday noon
    assert next_run_at(now, 6, 30, False) == _dt(2026, 7, 18, 6, 30)


def test_exact_boundary_goes_to_next_day():
    now = _dt(2026, 7, 15, 6, 30)
    assert next_run_at(now, 6, 30, True) == _dt(2026, 7, 16, 6, 30)
