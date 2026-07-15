from __future__ import annotations

from pydantic import BaseModel, Field


class UserSettings(BaseModel):
    weight_technical: float = Field(0.40, ge=0, le=1)
    weight_fed: float = Field(0.20, ge=0, le=1)
    weight_macro: float = Field(0.20, ge=0, le=1)
    weight_news: float = Field(0.20, ge=0, le=1)
    confidence_threshold: float = Field(55.0, ge=0, le=100)
    account_size: float = Field(10_000.0, gt=0)
    risk_percent: float = Field(1.0, gt=0, le=100)
    default_timeframe: str = "15m"


class ProviderInfo(BaseModel):
    price_provider: str
    calendar_provider: str
    fedwatch_provider: str
    news_provider: str
    llm_provider: str
    llm_configured: bool
    symbol: str
