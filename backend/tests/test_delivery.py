from __future__ import annotations

import asyncio

import httpx

from app.delivery.channels import TelegramChannel, WebhookChannel, summary_text
from app.delivery.mdhtml import markdown_to_html
from app.schemas.outlook import DailyOutlook

MARKDOWN = """# XAU/USD Daily Outlook — 2026-07-15
*Constructive bias.*

## 1. Executive Summary
- **View: Bullish** (confidence 62/100). Spot at 2,685.50.
- Key levels: support 2,650 | resistance 2,700.

## 2. Market Recap
| Asset | Last | 1D |
| --- | ---: | ---: |
| Gold | 2,685.50 | +0.55% |

> **Disclaimer:** test disclaimer.
"""


def _outlook() -> DailyOutlook:
    return DailyOutlook(
        date="2026-07-15",
        generated_at="2026-07-15T06:00:00+00:00",
        title="XAU/USD Daily Outlook — 2026-07-15",
        markdown=MARKDOWN,
        writer_source="template",
    )


def test_summary_text_extracts_exec_summary_and_strips_markdown():
    text = summary_text(_outlook())
    assert "XAU/USD Daily Outlook — 2026-07-15" in text
    assert "View: Bullish" in text
    assert "**" not in text
    assert "Market Recap" not in text  # stops at section 2
    assert text.endswith("Full report attached.")


def test_summary_text_respects_limit():
    outlook = _outlook()
    outlook.markdown = outlook.markdown.replace(
        "- Key levels", "- " + "x" * 6000 + "\n- Key levels"
    )
    text = summary_text(outlook, limit=500)
    assert len(text) <= 500


def test_markdown_to_html_core_elements():
    html_out = markdown_to_html(MARKDOWN)
    assert "<h1>" in html_out
    assert "<h2>1. Executive Summary</h2>" in html_out
    assert "<strong>View: Bullish</strong>" in html_out
    assert "<table" in html_out and "<th>Asset</th>" in html_out and "<td>Gold</td>" in html_out
    assert "<blockquote>" in html_out
    assert "<ul>" in html_out and "<li>" in html_out


def test_markdown_to_html_escapes_raw_html():
    assert "<script>" not in markdown_to_html("hello <script>alert(1)</script>")


def test_telegram_channel_sends_message_and_document():
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json={"ok": True})

    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            channel = TelegramChannel(client, "TOKEN", ["111", "222"])
            result = await channel.send(_outlook())
            assert result.ok
            assert "2/2" in result.detail

    asyncio.run(run())
    assert len(calls) == 4  # sendMessage + sendDocument per chat
    assert calls[0].url.path.endswith("/sendMessage")
    assert calls[1].url.path.endswith("/sendDocument")


def test_telegram_channel_records_failures():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"ok": False})

    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            channel = TelegramChannel(client, "TOKEN", ["111"])
            result = await channel.send(_outlook())
            assert not result.ok

    asyncio.run(run())


def test_webhook_channel_posts_payload():
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        seen.update(json.loads(request.content))
        return httpx.Response(200)

    async def run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            channel = WebhookChannel(client, "https://example.com/hook")
            result = await channel.send(_outlook())
            assert result.ok

    asyncio.run(run())
    assert seen["type"] == "xau_daily_outlook"
    assert seen["date"] == "2026-07-15"
    assert seen["markdown"].startswith("# XAU/USD")
