import time

from app.schemas.signal import PillarScore
from app.scoring.fusion import fuse

NOW = int(time.time())
WEIGHTS = {"technical": 0.4, "fed": 0.2, "macro": 0.2, "news": 0.2}


def _pillar(name: str, score: float, coverage: float = 1.0) -> PillarScore:
    return PillarScore(name=name, score=score, weight=0.0, coverage=coverage, evidence=[])


def _all(score: float) -> list[PillarScore]:
    return [_pillar(n, score) for n in ("technical", "fed", "macro", "news")]


def test_unanimous_bullish():
    signal = fuse(_all(60.0), WEIGHTS, NOW)
    assert signal.bias == "bullish"
    assert signal.overall_score == 60.0
    assert signal.confidence == 75.0  # min(100, 60*1.25) * agreement 1 * coverage 1


def test_unanimous_bearish():
    signal = fuse(_all(-60.0), WEIGHTS, NOW)
    assert signal.bias == "bearish"
    assert signal.confidence == 75.0


def test_disagreement_lands_neutral_with_low_confidence():
    pillars = [
        _pillar("technical", 60.0),
        _pillar("fed", -60.0),
        _pillar("macro", -60.0),
        _pillar("news", -60.0),
    ]
    signal = fuse(pillars, WEIGHTS, NOW)
    assert signal.overall_score == -12.0
    assert signal.bias == "neutral"
    assert signal.confidence <= 35.0


def test_partial_disagreement_reduces_confidence():
    mixed = [
        _pillar("technical", 60.0),
        _pillar("fed", 60.0),
        _pillar("macro", 60.0),
        _pillar("news", -60.0),
    ]
    unanimous = fuse(_all(60.0), WEIGHTS, NOW)
    disagreeing = fuse(mixed, WEIGHTS, NOW)
    assert disagreeing.bias == "bullish"
    assert disagreeing.confidence < unanimous.confidence


def test_missing_pillar_coverage_dampens_confidence():
    partial = [
        _pillar("technical", 60.0),
        _pillar("fed", 60.0),
        _pillar("macro", 60.0),
        _pillar("news", 0.0, coverage=0.0),
    ]
    full = fuse(_all(60.0), WEIGHTS, NOW)
    reduced = fuse(partial, WEIGHTS, NOW)
    assert reduced.bias == "bullish"
    assert reduced.confidence < full.confidence
    assert reduced.overall_score == 60.0  # missing data doesn't drag the score


def test_high_impact_warning_caps_confidence():
    signal = fuse(_all(80.0), WEIGHTS, NOW, warnings=["High-impact event in 30 min: CPI"])
    assert signal.confidence <= 55.0
    assert signal.warnings


def test_stale_warning_caps_harder():
    signal = fuse(_all(80.0), WEIGHTS, NOW, warnings=["Price data is stale (45 min old)"])
    assert signal.confidence <= 40.0


def test_weights_are_attached_to_pillars():
    signal = fuse(_all(10.0), WEIGHTS, NOW)
    weight_map = {p.name: p.weight for p in signal.pillars}
    assert weight_map == {"technical": 0.4, "fed": 0.2, "macro": 0.2, "news": 0.2}


def test_price_passthrough_and_disclaimer():
    signal = fuse(_all(20.0), WEIGHTS, NOW, price=2415.5)
    assert signal.price == 2415.5
    assert "not financial advice" in signal.disclaimer.lower()
