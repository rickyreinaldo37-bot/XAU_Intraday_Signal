"""News pillar: keyword-based geopolitical risk index from recent headlines.

Rising geopolitical risk is bullish for gold (safe-haven flows); confirmed
de-escalation reduces the risk premium. Each headline contributes its keyword
weights with a recency decay (12h half-life).
"""
from __future__ import annotations

import math

from app.schemas.news import NewsItem
from app.schemas.signal import PillarScore

RISK_KEYWORDS: dict[str, float] = {
    "nuclear": 9.0,
    "invasion": 9.0,
    "war": 8.0,
    "airstrike": 7.0,
    "air strike": 7.0,
    "missile": 7.0,
    "attack": 7.0,
    "escalation": 7.0,
    "escalate": 6.0,
    "conflict": 6.0,
    "strike": 4.0,
    "troops": 5.0,
    "drone": 5.0,
    "sanctions": 5.0,
    "embargo": 5.0,
    "blockade": 6.0,
    "tension": 4.0,
    "clashes": 5.0,
    "hostilities": 6.0,
    "crisis": 4.0,
    "tariff": 3.0,
    "retaliation": 6.0,
    # de-escalation (negative = risk-reducing)
    "ceasefire": -6.0,
    "cease-fire": -6.0,
    "peace deal": -7.0,
    "peace agreement": -7.0,
    "truce": -5.0,
    "de-escalation": -6.0,
    "deescalation": -6.0,
    "diplomatic breakthrough": -5.0,
}

_HALF_LIFE_HOURS = 12.0
_RISK_CAP = 100.0


def score_headline(title: str) -> tuple[float, list[str]]:
    lowered = title.lower()
    matched: list[str] = []
    score = 0.0
    for keyword, weight in RISK_KEYWORDS.items():
        if keyword in lowered:
            matched.append(keyword)
            score += weight
    return score, matched


def annotate_items(items: list[NewsItem]) -> list[NewsItem]:
    out: list[NewsItem] = []
    for item in items:
        s, matched = score_headline(item.title)
        out.append(item.model_copy(update={"risk_score": s, "matched_keywords": matched}))
    return out


def risk_index(items: list[NewsItem], now_ts: int, lookback_hours: int = 48) -> float:
    total = 0.0
    for item in items:
        age_hours = (now_ts - item.ts) / 3600.0
        if age_hours < 0 or age_hours > lookback_hours:
            continue
        decay = math.exp(-age_hours / _HALF_LIFE_HOURS)
        total += item.risk_score * decay
    return max(0.0, min(_RISK_CAP, total))


def score_news(items: list[NewsItem], now_ts: int) -> PillarScore:
    if not items:
        return PillarScore(
            name="news",
            score=0.0,
            weight=0.0,
            coverage=0.0,
            evidence=["No recent geopolitical headlines available"],
        )

    annotated = annotate_items(items)
    index = risk_index(annotated, now_ts)
    # Risk premium maps 0..100 index onto 0..+70 score; a calm tape with
    # active de-escalation headlines can go mildly negative.
    score = index / _RISK_CAP * 70.0
    deesc = [i for i in annotated if i.risk_score < 0]
    if index < 10 and deesc:
        score = -min(30.0, sum(-i.risk_score for i in deesc))

    top = sorted(
        (i for i in annotated if i.matched_keywords),
        key=lambda i: abs(i.risk_score),
        reverse=True,
    )[:4]
    evidence = [f"Geopolitical risk index {index:.0f}/100"]
    evidence += [f"\"{i.title}\" [{', '.join(i.matched_keywords)}]" for i in top]
    if not top:
        evidence.append("No risk keywords in recent headlines - quiet tape")

    coverage = min(1.0, 0.3 + 0.05 * len(annotated))
    return PillarScore(
        name="news",
        score=round(max(-100.0, min(100.0, score)), 1),
        weight=0.0,
        coverage=round(coverage, 2),
        evidence=evidence,
    )
