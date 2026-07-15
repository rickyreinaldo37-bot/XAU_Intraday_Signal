"""Generate (and deliver) today's XAU outlook from the command line.

Usage:
    python -m app.outlook_cli                  # generate + deliver
    python -m app.outlook_cli --no-deliver     # generate only (prints report)
    python -m app.outlook_cli --print          # also print the markdown

Designed for cron / GitHub Actions: it builds the full provider stack from
environment variables, runs once, and exits non-zero only if the report could
not be produced at all. Delivery failures are reported but do not fail the
run (the report is still archived and written to OUTLOOK_DIR).
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import sys

import httpx

from app.ai.narrator import build_narrator
from app.ai.research_writer import build_research_writer
from app.core.cache import Cache
from app.core.config import get_settings
from app.db.base import Database
from app.delivery.channels import build_channels
from app.providers.registry import Providers
from app.services.market import MarketService
from app.services.outlook import OutlookService
from app.services.signal import SignalService

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("outlook_cli")


async def run(deliver: bool, print_markdown: bool) -> int:
    settings = get_settings()
    cache = Cache(settings.cache_url)
    await cache.connect()
    db = Database(settings.database_url)
    await db.create_all()

    async with httpx.AsyncClient() as client:
        providers = Providers(settings, client)
        market = MarketService(providers.price, cache)
        signal_service = SignalService(
            settings=settings,
            cache=cache,
            db=db,
            market=market,
            calendar=providers.calendar,
            fedwatch=providers.fedwatch,
            news=providers.news,
            narrator=build_narrator(
                settings.llm_provider,
                settings.anthropic_api_key,
                settings.anthropic_model,
                settings.llm_max_tokens,
            ),
        )
        service = OutlookService(
            settings=settings,
            db=db,
            signal_service=signal_service,
            macro_market=providers.macro_market,
            positioning=providers.positioning,
            writer=build_research_writer(
                settings.llm_provider,
                settings.anthropic_api_key,
                settings.anthropic_model,
                settings.outlook_max_tokens,
            ),
            channels=build_channels(settings, client),
        )

        try:
            outlook = await service.generate(trigger="cli", deliver=deliver)
        except Exception:  # noqa: BLE001
            logger.exception("outlook generation failed")
            await db.dispose()
            await cache.close()
            return 1

    await db.dispose()
    await cache.close()

    logger.info("outlook generated: %s (writer=%s)", outlook.title, outlook.writer_source)
    for d in outlook.deliveries:
        logger.info("delivery %s: %s (%s)", d.channel, "ok" if d.ok else "FAILED", d.detail)
    if print_markdown:
        print("\n" + outlook.markdown)
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate the daily XAU outlook")
    parser.add_argument("--no-deliver", action="store_true", help="skip delivery channels")
    parser.add_argument("--print", dest="print_md", action="store_true",
                        help="print the markdown report to stdout")
    args = parser.parse_args()
    sys.exit(asyncio.run(run(deliver=not args.no_deliver, print_markdown=args.print_md)))


if __name__ == "__main__":
    main()
