from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

Bias = Literal["bullish", "bearish", "neutral"]


class PillarScore(BaseModel):
    name: Literal["technical", "fed", "macro", "news"]
    score: float  # -100 .. +100
    weight: float  # weight used in fusion
    coverage: float  # 0..1 data availability/quality
    evidence: list[str] = []


class SignalResult(BaseModel):
    ts: int
    bias: Bias
    confidence: float  # 0..100
    overall_score: float  # -100..+100
    pillars: list[PillarScore]
    warnings: list[str] = []
    narrative: str = ""
    narrative_source: Literal["llm", "template"] = "template"
    price: float | None = None
    disclaimer: str = (
        "Decision support only - not financial advice. This tool never "
        "executes trades and profitability is never guaranteed."
    )


class SignalHistoryPoint(BaseModel):
    ts: str
    bias: Bias
    confidence: float
    overall_score: float
    price: float | None = None
