from __future__ import annotations

import math

from app.analysis.scenarios import build_scenarios


def _by_name(scenarios):
    return {s.name: s for s in scenarios}


def test_probabilities_sum_to_one_and_bounds():
    for score in (-100, -50, 0, 35, 100):
        for event in (False, True):
            s = build_scenarios(2600.0, 30.0, [2560.0], [2650.0], score, event)
            total = sum(x.probability for x in s)
            assert math.isclose(total, 1.0, abs_tol=1e-9), (score, event, total)
            assert all(0.0 < x.probability < 1.0 for x in s)


def test_bullish_signal_tilts_probabilities():
    neutral = _by_name(build_scenarios(2600.0, 30.0, [2560.0], [2650.0], 0, False))
    bullish = _by_name(build_scenarios(2600.0, 30.0, [2560.0], [2650.0], 60, False))
    assert bullish["Bull"].probability > neutral["Bull"].probability
    assert bullish["Bear"].probability < neutral["Bear"].probability


def test_event_risk_moves_mass_to_tails():
    quiet = _by_name(build_scenarios(2600.0, 30.0, [2560.0], [2650.0], 0, False))
    event = _by_name(build_scenarios(2600.0, 30.0, [2560.0], [2650.0], 0, True))
    assert event["Bull"].probability > quiet["Bull"].probability
    assert event["Bear"].probability > quiet["Bear"].probability
    assert event["Base"].probability < quiet["Base"].probability


def test_ranges_are_ordered_and_anchored_on_levels():
    s = _by_name(build_scenarios(2600.0, 30.0, [2560.0, 2520.0], [2650.0, 2700.0], 0, False))
    base, bull, bear = s["Base"], s["Bull"], s["Bear"]
    assert bear.price_low < bear.price_high <= base.price_high
    assert base.price_low < base.price_high
    assert bull.price_low < bull.price_high
    assert bull.price_high >= 2700.0  # second resistance anchors the bull target
    assert bear.price_low <= 2520.0   # second support anchors the bear target
    assert base.price_low >= 2560.0 and base.price_high <= 2650.0  # base clipped to S/R


def test_atr_fallback_when_missing():
    s = build_scenarios(2600.0, None, [], [], 0, False)
    assert len(s) == 3
    for scenario in s:
        assert scenario.price_low < scenario.price_high


def test_invalidation_mentions_levels():
    s = _by_name(build_scenarios(2600.0, 30.0, [2560.0], [2650.0], 0, False))
    assert "2,650" in s["Bull"].invalidation
    assert "2,560" in s["Bear"].invalidation
