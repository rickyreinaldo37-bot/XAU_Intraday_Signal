import time

from app.schemas.analysis import IndicatorSnapshot, Level, TechnicalSummary, TrendAssessment
from app.schemas.signal import PillarScore, SignalResult
from app.services.planner import suggest_plan

NOW = int(time.time())


def _signal(bias: str, confidence: float) -> SignalResult:
    return SignalResult(
        ts=NOW, bias=bias, confidence=confidence, overall_score=50.0,
        pillars=[PillarScore(name="technical", score=50.0, weight=0.4, coverage=1.0)],
    )


def _technical(price: float = 2400.0, atr: float = 10.0) -> TechnicalSummary:
    return TechnicalSummary(
        timeframe="15m",
        as_of_ts=NOW,
        last_price=price,
        trend=TrendAssessment(direction="up", strength=0.8, structure="HH/HL"),
        levels=[
            Level(price=2380.0, kind="support", touches=3, strength=0.9, last_touch_ts=NOW),
            Level(price=2440.0, kind="resistance", touches=2, strength=0.7, last_touch_ts=NOW),
        ],
        structure_events=[],
        order_blocks=[],
        fvgs=[],
        swings=[],
        indicators=IndicatorSnapshot(atr=atr),
    )


def test_bullish_signal_produces_long_plan_with_correct_sizing():
    plan = suggest_plan(
        _signal("bullish", 70.0), _technical(),
        account_size=10_000.0, risk_percent=1.0, confidence_threshold=55.0,
    )
    assert plan.stance == "long"
    assert plan.entry == 2400.0
    assert plan.stop_loss == 2375.0  # support 2380 - 0.5 * ATR(10)
    assert plan.take_profit_1 == 2440.0  # nearest resistance, RR 1.6 >= 1.5
    assert plan.rr_ratio == 1.6
    assert plan.risk_amount == 100.0  # 1% of 10k
    # $100 risk / (25 points * $100/point/lot) = 0.04 lots
    assert plan.size_lots == 0.04
    assert plan.rationale


def test_bearish_signal_produces_short_plan():
    plan = suggest_plan(
        _signal("bearish", 65.0), _technical(),
        account_size=10_000.0, risk_percent=1.0, confidence_threshold=55.0,
    )
    assert plan.stance == "short"
    assert plan.stop_loss == 2445.0  # resistance 2440 + 0.5 * ATR
    assert plan.take_profit_1 is not None and plan.take_profit_1 < 2400.0


def test_low_confidence_stands_aside():
    plan = suggest_plan(
        _signal("bullish", 40.0), _technical(),
        account_size=10_000.0, risk_percent=1.0, confidence_threshold=55.0,
    )
    assert plan.stance == "stand_aside"
    assert plan.entry is None


def test_neutral_bias_stands_aside():
    plan = suggest_plan(
        _signal("neutral", 90.0), _technical(),
        account_size=10_000.0, risk_percent=1.0, confidence_threshold=55.0,
    )
    assert plan.stance == "stand_aside"


def test_min_rr_enforced_when_target_too_close():
    technical = _technical()
    technical = technical.model_copy(update={
        "levels": [
            Level(price=2380.0, kind="support", touches=3, strength=0.9, last_touch_ts=NOW),
            Level(price=2410.0, kind="resistance", touches=2, strength=0.7, last_touch_ts=NOW),
        ]
    })
    plan = suggest_plan(
        _signal("bullish", 70.0), technical,
        account_size=10_000.0, risk_percent=1.0, confidence_threshold=55.0,
    )
    # risk = 2400 - 2375 = 25; resistance at 2410 is only 0.4R away -> extended to 1.5R
    assert plan.take_profit_1 == 2400.0 + 1.5 * 25.0
    assert plan.rr_ratio == 1.5
