import time

from app.schemas.fedwatch import FedWatchOutlook
from app.schemas.news import NewsItem
from app.scoring.fed import score_fed
from app.scoring.news import annotate_items, risk_index, score_headline, score_news

NOW = int(time.time())


def _item(title: str, hours_ago: float) -> NewsItem:
    return NewsItem(title=title, ts=NOW - int(hours_ago * 3600))


def test_headline_keyword_scoring():
    score, matched = score_headline("Missile attack sparks fears of wider war")
    assert score > 15  # missile + attack + war
    assert {"missile", "attack", "war"} <= set(matched)

    score2, matched2 = score_headline("Ceasefire agreement signed after peace deal")
    assert score2 < 0
    assert "ceasefire" in matched2


def test_war_headlines_bullish_gold():
    items = [
        _item("Invasion escalates as troops mass on border", 2),
        _item("Airstrike hits capital, war fears grow", 5),
    ]
    pillar = score_news(items, NOW)
    assert pillar.score > 20
    assert pillar.coverage > 0
    assert any("risk index" in e.lower() for e in pillar.evidence)


def test_quiet_deescalation_tape_mildly_bearish():
    items = [_item("Ceasefire holds as peace deal talks progress", 3)]
    pillar = score_news(items, NOW)
    assert pillar.score < 0


def test_risk_decays_with_age():
    fresh = annotate_items([_item("War escalation feared after attack", 1)])
    stale = annotate_items([_item("War escalation feared after attack", 40)])
    assert risk_index(fresh, NOW) > risk_index(stale, NOW)


def test_no_news_zero_coverage():
    pillar = score_news([], NOW)
    assert pillar.coverage == 0.0
    assert pillar.score == 0.0


def _outlook(probabilities: dict[str, float], expected: float) -> FedWatchOutlook:
    return FedWatchOutlook(
        meeting_date="2026-07-29",
        days_to_meeting=14,
        current_target_range="3.50-3.75",
        probabilities=probabilities,
        expected_move_bps=expected,
        source="fedfunds",
        as_of_ts=NOW,
    )


def test_priced_cut_is_bullish_gold():
    pillar = score_fed(_outlook({"-25": 0.8, "0": 0.2}, expected=-20.0))
    assert pillar.score == 40.0  # -20 bps * -2
    assert any("cut" in e for e in pillar.evidence)


def test_priced_hike_is_bearish_gold():
    pillar = score_fed(_outlook({"25": 0.6, "0": 0.4}, expected=15.0))
    assert pillar.score == -30.0


def test_missing_outlook_zero_coverage():
    pillar = score_fed(None)
    assert pillar.coverage == 0.0
    assert pillar.score == 0.0
