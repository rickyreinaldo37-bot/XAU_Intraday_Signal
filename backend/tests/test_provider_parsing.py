import pytest

from app.providers.base import ProviderError
from app.providers.news import parse_feed
from app.providers.prices import aggregate_candles, parse_yahoo_chart
from app.schemas.market import Candle


def test_parse_yahoo_chart_skips_null_rows():
    payload = {
        "chart": {
            "result": [
                {
                    "timestamp": [1000, 2000, 3000],
                    "indicators": {
                        "quote": [
                            {
                                "open": [10.0, None, 12.0],
                                "high": [11.0, 12.5, 13.0],
                                "low": [9.5, 11.0, 11.5],
                                "close": [10.5, 12.0, 12.5],
                                "volume": [100, 200, None],
                            }
                        ]
                    },
                }
            ]
        }
    }
    candles = parse_yahoo_chart(payload)
    assert len(candles) == 2  # middle row dropped (null open)
    assert candles[0].ts == 1000 and candles[0].close == 10.5
    assert candles[1].volume == 0.0  # null volume tolerated


def test_parse_yahoo_chart_bad_payload_raises():
    with pytest.raises(ProviderError):
        parse_yahoo_chart({"chart": {}})


def test_aggregate_candles_4h():
    hour = 3600
    base = 1_700_000_000 - (1_700_000_000 % (4 * hour))
    candles = [
        Candle(ts=base, open=10, high=12, low=9, close=11, volume=5),
        Candle(ts=base + hour, open=11, high=14, low=10, close=13, volume=5),
        Candle(ts=base + 4 * hour, open=13, high=15, low=12, close=14, volume=7),
    ]
    agg = aggregate_candles(candles, 4 * hour)
    assert len(agg) == 2
    first = agg[0]
    assert first.open == 10 and first.close == 13
    assert first.high == 14 and first.low == 9
    assert first.volume == 10
    assert agg[1].ts == base + 4 * hour


RSS_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>Feed</title>
<item>
  <title>Missile strikes escalate conflict - Reuters</title>
  <link>https://example.com/a</link>
  <pubDate>Tue, 14 Jul 2026 08:00:00 GMT</pubDate>
</item>
<item>
  <title>Gold steadies as traders await CPI - Reuters</title>
  <link>https://example.com/b</link>
  <pubDate>Tue, 14 Jul 2026 07:00:00 GMT</pubDate>
</item>
</channel></rss>"""


def test_parse_rss_feed_with_google_style_titles():
    items = parse_feed(RSS_SAMPLE)
    assert len(items) == 2
    assert items[0].title == "Missile strikes escalate conflict"
    assert items[0].source == "Reuters"
    assert items[0].url == "https://example.com/a"
    assert items[0].ts > 0


def test_parse_feed_garbage_returns_empty():
    assert parse_feed("this is not xml") == []
