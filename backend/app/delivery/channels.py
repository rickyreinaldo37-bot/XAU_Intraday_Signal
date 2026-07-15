"""Client delivery channels for the daily outlook.

- TelegramChannel: a short plain-text summary message plus the full report
  attached as a Markdown document, per configured chat.
- EmailChannel   : multipart email (plain Markdown + rendered HTML) over SMTP.
- WebhookChannel : POSTs the report as JSON to any endpoint (Slack bridges,
  CRMs, client portals, ...).

Channels are independent: a failure in one is recorded in the delivery result
and never blocks the others or the report itself.
"""
from __future__ import annotations

import asyncio
import logging
import re
import smtplib
from abc import ABC, abstractmethod
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import httpx

from app.delivery.mdhtml import markdown_to_html, wrap_email_html
from app.schemas.outlook import DailyOutlook, DeliveryResult

logger = logging.getLogger(__name__)

_TELEGRAM_TEXT_LIMIT = 4000


def summary_text(outlook: DailyOutlook, limit: int = _TELEGRAM_TEXT_LIMIT) -> str:
    """Plain-text executive summary: title + section 1, markdown stripped."""
    lines = outlook.markdown.splitlines()
    picked: list[str] = []
    in_exec = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("## "):
            if in_exec:
                break
            in_exec = stripped.lower().startswith("## 1")
            continue
        if stripped.startswith("# ") or in_exec:
            picked.append(stripped)
    text = "\n".join(picked).strip() or outlook.markdown[:limit]
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"(?<!\*)\*([^*]+?)\*(?!\*)", r"\1", text)
    text = text.replace("# ", "").replace("`", "")
    footer = "\n\nFull report attached."
    if len(text) + len(footer) > limit:
        text = text[: limit - len(footer) - 1] + "…"
    return text + footer


class DeliveryChannel(ABC):
    name: str = "base"

    @abstractmethod
    async def send(self, outlook: DailyOutlook) -> DeliveryResult: ...


class TelegramChannel(DeliveryChannel):
    name = "telegram"

    def __init__(self, client: httpx.AsyncClient, bot_token: str, chat_ids: list[str]) -> None:
        self._client = client
        self._token = bot_token
        self._chat_ids = chat_ids

    async def send(self, outlook: DailyOutlook) -> DeliveryResult:
        base = f"https://api.telegram.org/bot{self._token}"
        text = summary_text(outlook)
        document = outlook.markdown.encode("utf-8")
        filename = f"xau_outlook_{outlook.date}.md"
        errors: list[str] = []
        for chat_id in self._chat_ids:
            try:
                resp = await self._client.post(
                    f"{base}/sendMessage",
                    json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
                    timeout=20,
                )
                resp.raise_for_status()
                resp = await self._client.post(
                    f"{base}/sendDocument",
                    data={"chat_id": chat_id, "caption": outlook.title[:1000]},
                    files={"document": (filename, document, "text/markdown")},
                    timeout=40,
                )
                resp.raise_for_status()
            except Exception as exc:  # noqa: BLE001
                logger.warning("telegram delivery to %s failed: %s", chat_id, exc)
                errors.append(f"{chat_id}: {exc}")
        ok = not errors
        detail = f"sent to {len(self._chat_ids) - len(errors)}/{len(self._chat_ids)} chats"
        if errors:
            detail += f" ({'; '.join(errors[:2])})"
        return DeliveryResult(channel=self.name, ok=ok, detail=detail)


class EmailChannel(DeliveryChannel):
    name = "email"

    def __init__(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        sender: str,
        recipients: list[str],
        starttls: bool = True,
    ) -> None:
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._sender = sender
        self._recipients = recipients
        self._starttls = starttls

    def _build_message(self, outlook: DailyOutlook) -> MIMEMultipart:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = outlook.title
        msg["From"] = self._sender
        msg["To"] = ", ".join(self._recipients)
        msg.attach(MIMEText(outlook.markdown, "plain", "utf-8"))
        html_body = wrap_email_html(markdown_to_html(outlook.markdown), outlook.title)
        msg.attach(MIMEText(html_body, "html", "utf-8"))
        return msg

    def _send_sync(self, msg: MIMEMultipart) -> None:
        if self._port == 465:
            server: smtplib.SMTP = smtplib.SMTP_SSL(self._host, self._port, timeout=30)
        else:
            server = smtplib.SMTP(self._host, self._port, timeout=30)
        try:
            if self._starttls and self._port != 465:
                server.starttls()
            if self._username:
                server.login(self._username, self._password)
            server.sendmail(self._sender, self._recipients, msg.as_string())
        finally:
            server.quit()

    async def send(self, outlook: DailyOutlook) -> DeliveryResult:
        try:
            await asyncio.to_thread(self._send_sync, self._build_message(outlook))
            return DeliveryResult(
                channel=self.name, ok=True,
                detail=f"sent to {len(self._recipients)} recipient(s)",
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("email delivery failed: %s", exc)
            return DeliveryResult(channel=self.name, ok=False, detail=str(exc))


class WebhookChannel(DeliveryChannel):
    name = "webhook"

    def __init__(self, client: httpx.AsyncClient, url: str) -> None:
        self._client = client
        self._url = url

    async def send(self, outlook: DailyOutlook) -> DeliveryResult:
        payload = {
            "type": "xau_daily_outlook",
            "date": outlook.date,
            "generated_at": outlook.generated_at,
            "title": outlook.title,
            "writer_source": outlook.writer_source,
            "markdown": outlook.markdown,
        }
        try:
            resp = await self._client.post(self._url, json=payload, timeout=30)
            resp.raise_for_status()
            return DeliveryResult(channel=self.name, ok=True, detail=f"HTTP {resp.status_code}")
        except Exception as exc:  # noqa: BLE001
            logger.warning("webhook delivery failed: %s", exc)
            return DeliveryResult(channel=self.name, ok=False, detail=str(exc))


def build_channels(settings, client: httpx.AsyncClient) -> list[DeliveryChannel]:
    """Instantiate every channel that has configuration present."""
    channels: list[DeliveryChannel] = []
    if settings.telegram_bot_token and settings.telegram_chat_id_list:
        channels.append(
            TelegramChannel(client, settings.telegram_bot_token, settings.telegram_chat_id_list)
        )
    if settings.smtp_host and settings.outlook_email_to_list:
        channels.append(
            EmailChannel(
                host=settings.smtp_host,
                port=settings.smtp_port,
                username=settings.smtp_user,
                password=settings.smtp_password,
                sender=settings.smtp_from or settings.smtp_user,
                recipients=settings.outlook_email_to_list,
                starttls=settings.smtp_starttls,
            )
        )
    if settings.outlook_webhook_url:
        channels.append(WebhookChannel(client, settings.outlook_webhook_url))
    return channels
