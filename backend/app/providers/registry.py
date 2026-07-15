"""Build the provider set from configuration (single place to swap sources)."""
from __future__ import annotations

import httpx

from app.core.config import Settings
from app.providers.base import (
    CalendarProvider,
    FedWatchProvider,
    MacroMarketProvider,
    NewsProvider,
    PositioningProvider,
    PriceProvider,
)
from app.providers.economic_calendar import (
    ChainedCalendarProvider,
    FixtureCalendarProvider,
    ForexFactoryCalendarProvider,
    InvestingLiveCalendarProvider,
    TradingViewCalendarProvider,
)
from app.providers.fedwatch import (
    ChainedFedWatchProvider,
    FedFundsFuturesProvider,
    FixtureFedWatchProvider,
    StaticFedWatchProvider,
)
from app.providers.macro_market import (
    FixtureMacroMarketProvider,
    YahooMacroMarketProvider,
    parse_universe,
)
from app.providers.news import FixtureNewsProvider, RssNewsProvider
from app.providers.positioning import (
    CftcPositioningProvider,
    DisabledPositioningProvider,
    FixturePositioningProvider,
)
from app.providers.prices import (
    SyntheticPriceProvider,
    TwelveDataPriceProvider,
    YahooPriceProvider,
)


class Providers:
    def __init__(self, settings: Settings, client: httpx.AsyncClient) -> None:
        self.settings = settings
        self.price = _build_price(settings, client)
        self.calendar = _build_calendar(settings, client)
        self.fedwatch = _build_fedwatch(settings, client)
        self.news = _build_news(settings, client)
        self.macro_market = _build_macro_market(settings, client)
        self.positioning = _build_positioning(settings, client)


def _build_price(settings: Settings, client: httpx.AsyncClient) -> PriceProvider:
    if settings.price_provider == "twelvedata":
        return TwelveDataPriceProvider(client, settings.twelvedata_api_key, settings.twelvedata_symbol)
    if settings.price_provider == "synthetic":
        return SyntheticPriceProvider()
    return YahooPriceProvider(client, settings.yahoo_symbol)


def _build_calendar(settings: Settings, client: httpx.AsyncClient) -> CalendarProvider:
    tv = TradingViewCalendarProvider(client, countries=["US"])
    ff = ForexFactoryCalendarProvider(client)
    fixture = FixtureCalendarProvider()
    chain: list[CalendarProvider]
    if settings.calendar_provider == "investinglive" and settings.investinglive_calendar_url:
        chain = [InvestingLiveCalendarProvider(client, settings.investinglive_calendar_url), tv, ff, fixture]
    elif settings.calendar_provider == "forexfactory":
        chain = [ff, tv, fixture]
    elif settings.calendar_provider == "fixture":
        chain = [fixture]
    else:
        chain = [tv, ff, fixture]
    return ChainedCalendarProvider(chain)


def _build_fedwatch(settings: Settings, client: httpx.AsyncClient) -> FedWatchProvider:
    static = StaticFedWatchProvider(settings)
    derived = FedFundsFuturesProvider(client, settings)
    fixture = FixtureFedWatchProvider(settings)
    if settings.fedwatch_provider == "static":
        return ChainedFedWatchProvider([static, derived, fixture])
    if settings.fedwatch_provider == "fixture":
        return ChainedFedWatchProvider([fixture])
    if settings.fedwatch_static_json.strip():
        return ChainedFedWatchProvider([static, derived, fixture])
    return ChainedFedWatchProvider([derived, fixture])


def _build_news(settings: Settings, client: httpx.AsyncClient) -> NewsProvider:
    if settings.news_provider == "fixture":
        return FixtureNewsProvider()
    feeds = [f.strip() for f in settings.news_feeds.split(",") if f.strip()] or None
    return RssNewsProvider(client, feeds)


def _build_macro_market(settings: Settings, client: httpx.AsyncClient) -> MacroMarketProvider:
    if settings.macro_market_provider == "fixture":
        return FixtureMacroMarketProvider()
    universe = parse_universe(settings.outlook_universe) or None
    gold_symbol = settings.yahoo_symbol if settings.price_provider != "synthetic" else "GC=F"
    return YahooMacroMarketProvider(
        client,
        gold_symbol=gold_symbol,
        fred_api_key=settings.fred_api_key,
        universe=universe,
    )


def _build_positioning(settings: Settings, client: httpx.AsyncClient) -> PositioningProvider:
    if settings.positioning_provider == "fixture":
        return FixturePositioningProvider()
    if settings.positioning_provider == "none":
        return DisabledPositioningProvider()
    return CftcPositioningProvider(client, settings.gld_holdings_url)
