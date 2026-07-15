from __future__ import annotations

import asyncio

from app.ai.narrator import TemplateNarrator
from app.ai.research_writer import SECTION_HEADINGS, TemplateResearchWriter
from app.core.cache import Cache
from app.core.config import Settings
from app.db.base import Database
from app.providers.economic_calendar import FixtureCalendarProvider
from app.providers.fedwatch import FixtureFedWatchProvider
from app.providers.macro_market import FixtureMacroMarketProvider
from app.providers.news import FixtureNewsProvider
from app.providers.positioning import FixturePositioningProvider
from app.providers.prices import SyntheticPriceProvider
from app.services.market import MarketService
from app.services.outlook import OutlookService
from app.services.signal import SignalService


def make_service(tmp_path) -> tuple[OutlookService, Database]:
    settings = Settings(
        _env_file=None,
        price_provider="synthetic",
        calendar_provider="fixture",
        fedwatch_provider="fixture",
        news_provider="fixture",
        llm_provider="none",
        outlook_dir=str(tmp_path / "outlooks"),
        database_url=f"sqlite+aiosqlite:///{tmp_path}/test.db",
    )
    cache = Cache("")
    db = Database(settings.database_url)
    market = MarketService(SyntheticPriceProvider(), cache)
    signal_service = SignalService(
        settings=settings,
        cache=cache,
        db=db,
        market=market,
        calendar=FixtureCalendarProvider(),
        fedwatch=FixtureFedWatchProvider(settings),
        news=FixtureNewsProvider(),
        narrator=TemplateNarrator(),
    )
    outlook_service = OutlookService(
        settings=settings,
        db=db,
        signal_service=signal_service,
        macro_market=FixtureMacroMarketProvider(),
        positioning=FixturePositioningProvider(),
        writer=TemplateResearchWriter(),
        channels=[],
    )
    return outlook_service, db


def test_evidence_pack_is_complete_offline(tmp_path):
    async def run():
        service, db = make_service(tmp_path)
        await db.create_all()
        evidence = await service.build_evidence()
        await db.dispose()
        return evidence

    evidence = asyncio.run(run())
    assert evidence.spot is not None and evidence.spot.last > 0
    assert len(evidence.cross_asset.assets) >= 5
    assert evidence.cross_asset.derived.gold_atr_14d is not None
    assert evidence.cross_asset.derived.gold_silver_ratio is not None
    assert evidence.fedwatch is not None
    assert evidence.signal is not None
    assert len(evidence.scenarios) == 3
    assert abs(sum(s.probability for s in evidence.scenarios) - 1.0) < 1e-9
    assert evidence.positioning.cot is not None
    assert evidence.news.risk_index >= 0
    assert evidence.macro.indicators  # fixture macro series present
    assert evidence.data_sources["cross_asset"] == "fixture"


def test_generate_archives_and_round_trips(tmp_path):
    async def run():
        service, db = make_service(tmp_path)
        await db.create_all()
        outlook = await service.generate(trigger="test", deliver=False)
        latest = await service.latest()
        history = await service.history()
        fetched = await service.get(outlook.id)
        last_date = await service.last_generated_date()
        await db.dispose()
        return outlook, latest, history, fetched, last_date

    outlook, latest, history, fetched, last_date = asyncio.run(run())

    assert outlook.id is not None
    assert outlook.writer_source == "template"
    assert outlook.trigger == "test"
    for heading in SECTION_HEADINGS:
        assert heading in outlook.markdown
    assert "Disclaimer" in outlook.markdown
    assert "Data sources" in outlook.markdown

    assert latest is not None and latest.id == outlook.id
    assert latest.markdown == outlook.markdown
    assert latest.evidence is not None and len(latest.evidence.scenarios) == 3

    assert len(history) == 1 and history[0].id == outlook.id
    assert fetched is not None and fetched.title == outlook.title
    assert last_date == outlook.date

    # file copy written to OUTLOOK_DIR
    files = list((tmp_path / "outlooks").glob("*.md"))
    assert len(files) == 1
    assert files[0].read_text().startswith("# ")


def test_key_levels_dedupe(tmp_path):
    async def run():
        service, db = make_service(tmp_path)
        await db.create_all()
        evidence = await service.build_evidence()
        await db.dispose()
        return evidence

    evidence = asyncio.run(run())
    prices = [(lv.kind, round(lv.price)) for lv in evidence.key_levels]
    assert len(prices) == len(set(prices)), "levels should be deduplicated"
