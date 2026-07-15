from __future__ import annotations

from pydantic import BaseModel


class NewsItem(BaseModel):
    title: str
    url: str = ""
    source: str = ""
    ts: int  # unix seconds (UTC)
    risk_score: float = 0.0  # signed contribution to geopolitical risk
    matched_keywords: list[str] = []


class NewsResponse(BaseModel):
    items: list[NewsItem]
    risk_index: float  # 0..100 aggregate geopolitical risk
    source: str
