"""Application configuration.

All configuration comes from environment variables (see .env.example at the
repository root). Runtime user preferences (pillar weights, risk defaults)
live in the database and can be edited from the Settings page; the values
here act as the initial defaults.
"""
from __future__ import annotations

from datetime import date
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

# FOMC decision days (second day of each scheduled meeting).
# 2026 dates are the Fed's published schedule; 2027 dates are tentative.
# Override with the FOMC_MEETINGS env var when the Fed updates its calendar.
DEFAULT_FOMC_MEETINGS: tuple[str, ...] = (
    "2026-01-28",
    "2026-03-18",
    "2026-04-29",
    "2026-06-17",
    "2026-07-29",
    "2026-09-16",
    "2026-10-28",
    "2026-12-09",
    "2027-01-27",
    "2027-03-17",
    "2027-04-28",
    "2027-06-16",
    "2027-07-28",
    "2027-09-15",
    "2027-10-27",
    "2027-12-08",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "dev"
    cors_origins: str = "http://localhost:3000"

    database_url: str = "sqlite+aiosqlite:///./data/gold_terminal.db"
    cache_url: str = ""

    # Price feed
    price_provider: str = "yahoo"  # yahoo | twelvedata | synthetic
    yahoo_symbol: str = "GC=F"
    twelvedata_api_key: str = ""
    twelvedata_symbol: str = "XAU/USD"
    primary_timeframe: str = "15m"
    context_timeframe: str = "1h"

    # Economic calendar
    calendar_provider: str = "tradingview"  # tradingview | forexfactory | investinglive | fixture
    calendar_currencies: str = "USD"
    investinglive_calendar_url: str = ""

    # FedWatch
    fedwatch_provider: str = "fedfunds"  # fedfunds | static | fixture
    fed_target_range: str = "3.50-3.75"
    fed_effr: str = ""
    fedwatch_static_json: str = ""
    fomc_meetings: str = ""

    # News
    news_provider: str = "rss"  # rss | fixture
    news_feeds: str = ""
    news_max_items: int = 40

    # LLM
    llm_provider: str = "anthropic"  # anthropic | none
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-opus-4-8"
    llm_max_tokens: int = 1200

    # Daily outlook agent
    outlook_enabled: bool = True  # in-app daily scheduler on/off
    outlook_hour_utc: int = 6
    outlook_minute_utc: int = 0
    outlook_weekdays_only: bool = True
    outlook_max_tokens: int = 8000  # research note is long-form
    outlook_dir: str = "./data/outlooks"  # file copy of each report ("" disables)
    macro_market_provider: str = "yahoo"  # yahoo | fixture
    positioning_provider: str = "cftc"  # cftc | fixture | none
    fred_api_key: str = ""  # free key from fred.stlouisfed.org for real yields
    gld_holdings_url: str = (
        "https://www.spdrgoldshares.com/assets/dynamic/GLD/GLD_US_archive_EN.csv"
    )
    # Optional universe override: "SYMBOL|Label|unit;..." (unit: usd|index|pct_yield)
    outlook_universe: str = ""

    # Outlook delivery channels (each optional)
    telegram_bot_token: str = ""
    telegram_chat_ids: str = ""  # comma separated
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_starttls: bool = True
    outlook_email_to: str = ""  # comma separated
    outlook_webhook_url: str = ""

    # Signal engine defaults
    weight_technical: float = 0.40
    weight_fed: float = 0.20
    weight_macro: float = 0.20
    weight_news: float = 0.20
    confidence_threshold: float = 55.0

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def calendar_currency_list(self) -> list[str]:
        return [c.strip().upper() for c in self.calendar_currencies.split(",") if c.strip()]

    @property
    def telegram_chat_id_list(self) -> list[str]:
        return [c.strip() for c in self.telegram_chat_ids.split(",") if c.strip()]

    @property
    def outlook_email_to_list(self) -> list[str]:
        return [c.strip() for c in self.outlook_email_to.split(",") if c.strip()]

    @property
    def fomc_meeting_dates(self) -> list[date]:
        raw = self.fomc_meetings.strip()
        items = [s.strip() for s in raw.split(",") if s.strip()] if raw else list(DEFAULT_FOMC_MEETINGS)
        out: list[date] = []
        for item in items:
            try:
                out.append(date.fromisoformat(item))
            except ValueError:
                continue
        return sorted(out)

    @property
    def fed_target_midpoint(self) -> float:
        """Midpoint of the configured target range, in percent (e.g. 3.625)."""
        try:
            lo, hi = self.fed_target_range.replace("%", "").split("-")
            return (float(lo) + float(hi)) / 2.0
        except (ValueError, AttributeError):
            return 3.625

    @property
    def effective_fed_rate(self) -> float:
        if self.fed_effr.strip():
            try:
                return float(self.fed_effr)
            except ValueError:
                pass
        return self.fed_target_midpoint


@lru_cache
def get_settings() -> Settings:
    return Settings()
