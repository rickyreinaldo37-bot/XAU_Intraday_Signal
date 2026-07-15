import time

from app.schemas.calendar import EconomicEvent
from app.scoring.macro import classify_indicator, score_macro, surprise_z, upcoming_high_impact

NOW = int(time.time())


def _event(title: str, hours_ago: float, actual: str, forecast: str, impact: str = "high",
           country: str = "USD", previous: str | None = None) -> EconomicEvent:
    return EconomicEvent(
        title=title, country=country, ts=NOW - int(hours_ago * 3600),
        impact=impact, actual=actual, forecast=forecast, previous=previous,
    )


def test_hot_cpi_is_bearish_gold():
    events = [_event("CPI y/y", 2, actual="3.6%", forecast="3.2%")]
    pillar = score_macro(events, NOW)
    assert pillar.score < 0
    assert pillar.coverage > 0
    assert any("CPI" in e for e in pillar.evidence)


def test_cool_cpi_is_bullish_gold():
    events = [_event("CPI y/y", 2, actual="2.8%", forecast="3.2%")]
    assert score_macro(events, NOW).score > 0


def test_rising_unemployment_is_bullish_gold():
    events = [_event("Unemployment Rate", 3, actual="4.5%", forecast="4.1%")]
    assert score_macro(events, NOW).score > 0


def test_strong_nfp_is_bearish_gold():
    events = [_event("Nonfarm Payrolls", 3, actual="280K", forecast="180K")]
    assert score_macro(events, NOW).score < 0


def test_non_usd_events_ignored_by_default():
    events = [_event("CPI y/y", 2, actual="9.9%", forecast="3.0%", country="EUR")]
    pillar = score_macro(events, NOW)
    assert pillar.score == 0.0
    assert pillar.coverage == 0.0


def test_old_events_decay_out_of_window():
    events = [_event("CPI y/y", 72, actual="9.9%", forecast="3.0%")]
    assert score_macro(events, NOW, lookback_hours=36).coverage == 0.0


def test_recent_event_outweighs_older_opposite_event():
    events = [
        _event("CPI y/y", 30, actual="2.6%", forecast="3.2%"),  # bullish, old
        _event("CPI y/y", 1, actual="3.8%", forecast="3.2%"),  # bearish, fresh
    ]
    assert score_macro(events, NOW).score < 0


def test_upcoming_high_impact_detection():
    events = [
        _event("Retail Sales m/m", -1.0, actual="", forecast="0.4%"),  # 1h ahead, no actual
        _event("CPI y/y", 2, actual="3.2%", forecast="3.2%"),  # already out
    ]
    upcoming = upcoming_high_impact(events, NOW, horizon_hours=2.0)
    assert len(upcoming) == 1
    assert upcoming[0].title == "Retail Sales m/m"


def test_classify_and_surprise_helpers():
    assert classify_indicator("Core CPI m/m")[0] == -1.0
    assert classify_indicator("Initial Jobless Claims")[0] == +1.0
    assert classify_indicator("Random Speech") is None
    assert surprise_z(3.4, 3.2, 3.1) > 0
    assert surprise_z(3.0, 3.2, 3.1) < 0
    assert -2.0 <= surprise_z(100.0, 1.0, 1.0) <= 2.0  # clamped
