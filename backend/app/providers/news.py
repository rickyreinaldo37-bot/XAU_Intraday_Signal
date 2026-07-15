"""News providers.

Reuters retired its public RSS feeds, so the default configuration pulls
Reuters headlines through Google News RSS queries scoped to reuters.com
(geopolitics + gold/macro). Any RSS/Atom feeds can be substituted via the
NEWS_FEEDS env var - the parser handles both formats with the stdlib only.
"""
from __future__ import annotations

import email.utils
import logging
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import httpx

from app.providers.base import NewsProvider
from app.schemas.news import NewsItem

logger = logging.getLogger(__name__)
_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) GoldAITerminal/1.0"}

DEFAULT_FEEDS = [
    # Reuters geopolitical coverage via Google News
    (
        "https://news.google.com/rss/search?q=site:reuters.com+"
        "(war+OR+geopolitics+OR+sanctions+OR+missile+OR+ceasefire+OR+conflict)"
        "+when:2d&hl=en-US&gl=US&ceid=US:en"
    ),
    # Reuters gold / Fed / macro coverage via Google News
    (
        "https://news.google.com/rss/search?q=site:reuters.com+"
        "(gold+OR+%22federal+reserve%22+OR+inflation+OR+treasury+yields)"
        "+when:2d&hl=en-US&gl=US&ceid=US:en"
    ),
]

_ATOM_NS = "{http://www.w3.org/2005/Atom}"


def parse_feed(xml_text: str, fallback_source: str = "") -> list[NewsItem]:
    """Minimal RSS 2.0 + Atom parser (title, link, date, source)."""
    items: list[NewsItem] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        logger.warning("feed parse error: %s", exc)
        return items

    # RSS 2.0
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        if not title:
            continue
        link = (item.findtext("link") or "").strip()
        source = (item.findtext("source") or fallback_source or "").strip()
        ts = _parse_rfc822(item.findtext("pubDate"))
        title, source = _split_source_suffix(title, source)
        items.append(NewsItem(title=title, url=link, source=source, ts=ts))

    # Atom
    for entry in root.iter(f"{_ATOM_NS}entry"):
        title = (entry.findtext(f"{_ATOM_NS}title") or "").strip()
        if not title:
            continue
        link_el = entry.find(f"{_ATOM_NS}link")
        link = link_el.get("href", "") if link_el is not None else ""
        ts = _parse_iso(entry.findtext(f"{_ATOM_NS}updated") or entry.findtext(f"{_ATOM_NS}published"))
        title, source = _split_source_suffix(title, fallback_source)
        items.append(NewsItem(title=title, url=link, source=source, ts=ts))

    return items


def _split_source_suffix(title: str, source: str) -> tuple[str, str]:
    """Google News titles look like 'Headline - Reuters'."""
    if " - " in title:
        head, _, tail = title.rpartition(" - ")
        if head and len(tail) < 40:
            return head.strip(), (source or tail.strip())
    return title, source


def _parse_rfc822(raw: str | None) -> int:
    if raw:
        try:
            dt = email.utils.parsedate_to_datetime(raw)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return int(dt.timestamp())
        except (TypeError, ValueError):
            pass
    return int(time.time())


def _parse_iso(raw: str | None) -> int:
    if raw:
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return int(dt.timestamp())
        except ValueError:
            pass
    return int(time.time())


class RssNewsProvider(NewsProvider):
    name = "rss"

    def __init__(self, client: httpx.AsyncClient, feeds: list[str] | None = None) -> None:
        self._client = client
        self._feeds = feeds or DEFAULT_FEEDS

    async def get_headlines(self, limit: int = 40) -> list[NewsItem]:
        collected: list[NewsItem] = []
        for feed in self._feeds:
            try:
                resp = await self._client.get(feed, headers=_UA, timeout=20, follow_redirects=True)
                resp.raise_for_status()
                collected.extend(parse_feed(resp.text))
            except Exception as exc:  # noqa: BLE001 - one bad feed shouldn't kill the rest
                logger.warning("news feed failed (%s): %s", feed[:60], exc)
        # Dedupe by title, newest first
        seen: set[str] = set()
        unique: list[NewsItem] = []
        for item in sorted(collected, key=lambda i: i.ts, reverse=True):
            key = item.title.lower()
            if key in seen:
                continue
            seen.add(key)
            unique.append(item)
        return unique[:limit]


class FixtureNewsProvider(NewsProvider):
    name = "fixture"

    async def get_headlines(self, limit: int = 40) -> list[NewsItem]:
        now = int(time.time())
        samples = [
            ("Middle East tensions escalate after strikes near shipping lanes", 2),
            ("Central banks continue gold purchases at record pace", 5),
            ("US and allies weigh new sanctions package", 8),
            ("Ceasefire talks resume amid cautious optimism", 20),
            ("Treasury yields slip as traders eye Fed cut timing", 26),
        ]
        return [
            NewsItem(title=t, url="", source="fixture", ts=now - h * 3600)
            for t, h in samples
        ][:limit]
