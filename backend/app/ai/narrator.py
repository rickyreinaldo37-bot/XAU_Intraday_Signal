"""AI narration of the signal: turn pillar evidence into a trader brief.

Two implementations behind one interface:
- AnthropicNarrator: Claude via the official anthropic SDK (async client).
- TemplateNarrator : deterministic fallback used when no API key is set or
  the API call fails, so the decision engine never depends on the LLM.

The LLM only *explains* the deterministic scores - it never changes them.
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod

from app.schemas.signal import SignalResult

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are the narration layer of an intraday XAU/USD (gold) decision-support "
    "terminal. You receive a deterministic signal: an overall bias, a confidence "
    "score, and per-pillar evidence (technicals, Fed expectations, macro data, "
    "geopolitical news). Write a concise trading brief for a professional "
    "intraday gold trader.\n\n"
    "Rules:\n"
    "- Do not invent data. Only reference the evidence provided.\n"
    "- Do not change or second-guess the numeric scores.\n"
    "- Structure: one-line stance summary, then 3-6 short bullet points that "
    "connect the strongest evidence across pillars, then one line on the main "
    "risk to the view (use the warnings if present).\n"
    "- Never promise profits and never instruct the user to execute a trade; "
    "this is decision support only.\n"
    "- Plain text only, no markdown headers, at most 160 words."
)


class Narrator(ABC):
    source: str = "template"

    @abstractmethod
    async def narrate(self, signal: SignalResult) -> str: ...


class TemplateNarrator(Narrator):
    source = "template"

    async def narrate(self, signal: SignalResult) -> str:
        lines = [
            f"{signal.bias.capitalize()} bias with {signal.confidence:.0f}/100 confidence "
            f"(composite score {signal.overall_score:+.0f})."
        ]
        for pillar in signal.pillars:
            if not pillar.evidence:
                continue
            tone = "supports" if pillar.score * signal.overall_score > 0 else "tempers"
            if signal.overall_score == 0 or pillar.score == 0 or pillar.coverage == 0:
                tone = "is neutral for"
            lines.append(f"- {pillar.name.capitalize()} ({pillar.score:+.0f}) {tone} the view: "
                         f"{pillar.evidence[0]}")
        if signal.warnings:
            lines.append(f"Risk: {signal.warnings[0]}")
        lines.append("Decision support only - not financial advice.")
        return "\n".join(lines)


class AnthropicNarrator(Narrator):
    source = "llm"

    def __init__(self, api_key: str, model: str, max_tokens: int = 1200) -> None:
        from anthropic import AsyncAnthropic

        self._client = AsyncAnthropic(api_key=api_key)
        self._model = model
        self._max_tokens = max_tokens
        self._fallback = TemplateNarrator()

    async def narrate(self, signal: SignalResult) -> str:
        try:
            response = await self._client.messages.create(
                model=self._model,
                max_tokens=self._max_tokens,
                system=SYSTEM_PROMPT,
                thinking={"type": "adaptive"},
                messages=[{"role": "user", "content": _signal_to_prompt(signal)}],
            )
            if response.stop_reason == "refusal":
                logger.warning("narration request refused; using template narrator")
                return await self._fallback.narrate(signal)
            text = "".join(
                block.text for block in response.content if block.type == "text"
            ).strip()
            if text:
                return text
        except Exception as exc:  # noqa: BLE001 - LLM outage must not break signals
            logger.warning("LLM narration failed (%s); using template narrator", exc)
        self.source = "template"
        return await self._fallback.narrate(signal)


def _signal_to_prompt(signal: SignalResult) -> str:
    parts = [
        f"Overall bias: {signal.bias} | confidence {signal.confidence:.0f}/100 | "
        f"composite score {signal.overall_score:+.1f}",
    ]
    if signal.price:
        parts.append(f"Last price: {signal.price:.2f}")
    for pillar in signal.pillars:
        parts.append(
            f"\n[{pillar.name.upper()}] score {pillar.score:+.1f}, "
            f"weight {pillar.weight:.2f}, data coverage {pillar.coverage:.2f}"
        )
        for evidence in pillar.evidence:
            parts.append(f"  - {evidence}")
    if signal.warnings:
        parts.append("\nWarnings:")
        for warning in signal.warnings:
            parts.append(f"  - {warning}")
    parts.append("\nWrite the brief now.")
    return "\n".join(parts)


def build_narrator(provider: str, api_key: str, model: str, max_tokens: int) -> Narrator:
    if provider == "anthropic" and api_key:
        try:
            return AnthropicNarrator(api_key, model, max_tokens)
        except Exception as exc:  # noqa: BLE001 - missing/broken SDK -> degrade
            logger.warning("failed to init Anthropic narrator (%s); using template", exc)
    return TemplateNarrator()
