"""Daily-outlook research writer.

AnthropicResearchWriter: Claude turns the deterministic evidence pack into an
institutional-style daily research note (streaming, adaptive thinking).
TemplateResearchWriter : fully deterministic fallback so the outlook is always
produced even with no API key or during an LLM outage.

The writer never invents numbers - every figure it may cite is in the
evidence pack, and the numeric tables in the report are rendered
deterministically by the service regardless of which writer ran.
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from datetime import datetime, timezone

from app.schemas.outlook import OutlookEvidence, Scenario

logger = logging.getLogger(__name__)

SECTION_HEADINGS = [
    "## 1. Executive Summary",
    "## 2. Market Recap",
    "## 3. Macro, Rates & the Fed",
    "## 4. Geopolitics & Safe-Haven Flows",
    "## 5. Positioning & Flows",
    "## 6. Technical Picture",
    "## 7. Scenarios — Next 24 Hours",
    "## 8. Day Ahead — Key Events",
    "## 9. Risks to the View",
]

SYSTEM_PROMPT = (
    "You are the senior precious-metals strategist on an independent research "
    "desk, writing the daily XAU/USD (spot gold) outlook that is distributed "
    "to professional clients before the session. Your standard is "
    "institutional sell-side research: precise, evidence-first, decision-"
    "useful, and honest about uncertainty.\n\n"
    "You receive a deterministic EVIDENCE PACK assembled from live market "
    "data (cross-asset moves, Fed pricing, macro releases, geopolitical news "
    "flow, futures/ETF positioning, technicals, and a scenario table). Write "
    "the note strictly from it.\n\n"
    "Hard rules:\n"
    "- Never invent, estimate, or extrapolate a number. Every figure, level, "
    "probability and date you cite must appear in the evidence pack. If a "
    "data point is missing, say so rather than guessing.\n"
    "- Keep the scenario probabilities and price ranges exactly as given.\n"
    "- Weigh the evidence like a strategist: connect rates/USD, Fed pricing, "
    "geopolitics, positioning and technicals into one coherent thesis; note "
    "where signals disagree.\n"
    "- Attribute clearly (e.g. 'fed funds futures imply', 'the CFTC report "
    "shows', 'the daily chart shows').\n"
    "- Professional hedged language; no hype, no certainty about the future, "
    "never promise returns, never instruct the reader to trade.\n"
    "- Output GitHub-flavored Markdown. Use EXACTLY these section headings "
    "in this order:\n" + "\n".join(SECTION_HEADINGS) + "\n"
    "- Start with a single H1 title line: '# XAU/USD Daily Outlook — "
    "<date>' followed by a one-line italic strapline stating the stance.\n"
    "- Executive Summary: 4-6 bullets, lead with the directional view and "
    "conviction, then the 2-3 dominant drivers and the key levels to watch.\n"
    "- Use compact Markdown tables where the evidence provides tabular data "
    "(market recap, scenarios, events calendar).\n"
    "- 700-1200 words. Dense and readable; no filler, no repetition of the "
    "same number in every section.\n"
    "- Do not add a disclaimer; it is appended automatically."
)


class ResearchWriter(ABC):
    source: str = "template"

    @abstractmethod
    async def write(self, evidence: OutlookEvidence) -> str: ...


# --------------------------------------------------------------------------
# Evidence serialization shared by both writers
# --------------------------------------------------------------------------

def _fmt(value: float | None, digits: int = 2, suffix: str = "") -> str:
    if value is None:
        return "n/a"
    return f"{value:,.{digits}f}{suffix}"


def _fmt_signed(value: float | None, digits: int = 2, suffix: str = "") -> str:
    if value is None:
        return "n/a"
    if round(value, digits) == 0:  # avoid the misleading "-0.0%"
        return f"{0:.{digits}f}{suffix}"
    return f"{value:+,.{digits}f}{suffix}"


def _ts_hm(ts: int) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%a %H:%M")


def _bp(change: float | None) -> str:
    return _fmt_signed(change * 100, 0, " bp") if change is not None else "n/a"


def asset_table(evidence: OutlookEvidence) -> str:
    lines = [
        "| Asset | Last | 1D | 5D | 1M |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for a in evidence.cross_asset.assets:
        if a.unit == "pct_yield":
            # Yields quoted in % with changes in basis points, desk convention.
            cells = [_fmt(a.last, 2, "%"), _bp(a.change_1d), _bp(a.change_5d), _bp(a.change_1m)]
        else:
            cells = [
                _fmt(a.last, 2),
                _fmt_signed(a.change_1d_pct, 2, "%"),
                _fmt_signed(a.change_5d_pct, 1, "%"),
                _fmt_signed(a.change_1m_pct, 1, "%"),
            ]
        lines.append(f"| {a.label} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def scenario_table(scenarios: list[Scenario]) -> str:
    lines = [
        "| Scenario | Probability | Range | Key drivers | Invalidation |",
        "| --- | ---: | --- | --- | --- |",
    ]
    for s in scenarios:
        drivers = "; ".join(s.drivers) if s.drivers else "—"
        lines.append(
            f"| {s.name} | {s.probability * 100:.0f}% | "
            f"{s.price_low:,.0f}–{s.price_high:,.0f} | {drivers} | {s.invalidation or '—'} |"
        )
    return "\n".join(lines)


def events_table(evidence: OutlookEvidence) -> str:
    if not evidence.upcoming_events:
        return "No scheduled high/medium-impact releases in the next 48 hours."
    lines = [
        "| Time (UTC) | Event | Impact | Forecast | Previous |",
        "| --- | --- | --- | ---: | ---: |",
    ]
    for e in evidence.upcoming_events[:10]:
        lines.append(
            f"| {_ts_hm(e.ts)} | {e.title} ({e.country}) | {e.impact} | "
            f"{e.forecast or '—'} | {e.previous or '—'} |"
        )
    return "\n".join(lines)


def levels_lines(evidence: OutlookEvidence) -> tuple[list[str], list[str]]:
    def describe(lv) -> str:
        touches = f"{lv.touches} touch" + ("es" if lv.touches != 1 else "")
        return f"{lv.price:,.0f} ({lv.timeframe}, {touches})"

    supports = [describe(lv) for lv in evidence.key_levels if lv.kind == "support"]
    resistances = [describe(lv) for lv in evidence.key_levels if lv.kind == "resistance"]
    return supports, resistances


def evidence_to_prompt(evidence: OutlookEvidence) -> str:
    """Serialize the evidence pack into a compact, unambiguous brief."""
    parts: list[str] = [
        f"EVIDENCE PACK — XAU/USD daily outlook for {evidence.as_of_date} "
        f"(data as of {datetime.fromtimestamp(evidence.as_of_ts, tz=timezone.utc):%Y-%m-%d %H:%M} UTC)",
    ]

    if evidence.spot:
        s = evidence.spot
        parts.append(
            f"\n[SPOT] {s.label} {s.last:,.2f} | 1d {_fmt_signed(s.change_1d_pct, 2, '%')} "
            f"| 5d {_fmt_signed(s.change_5d_pct, 2, '%')} | 1m {_fmt_signed(s.change_1m_pct, 2, '%')}"
        )

    parts.append("\n[CROSS-ASSET] (yield changes are in basis points)")
    parts.append(asset_table(evidence))
    d = evidence.cross_asset.derived
    parts.append(
        f"Derived: gold/silver ratio {_fmt(d.gold_silver_ratio, 1)} | "
        f"realized vol 20d {_fmt(d.gold_realized_vol_20d, 1, '%')} | "
        f"yesterday's move z-score {_fmt(d.gold_move_zscore_1d, 1)} | "
        f"corr(gold, DXY) 20d {_fmt(d.corr_gold_dxy_20d, 2)} | "
        f"corr(gold, US10Y) 20d {_fmt(d.corr_gold_us10y_20d, 2)} | "
        f"ATR(14d) {_fmt(d.gold_atr_14d, 1)} | "
        f"52w range {_fmt(d.gold_52w_low, 0)}–{_fmt(d.gold_52w_high, 0)}"
    )

    if evidence.macro.indicators:
        parts.append("\n[MACRO SERIES] (changes in percentage points / index points)")
        for m in evidence.macro.indicators:
            parts.append(
                f"- {m.label} ({m.series_id}): {m.value}{'' if m.unit == 'index' else '%'} "
                f"as of {m.as_of} | 1w {_fmt_signed(m.change_1w)} | 1m {_fmt_signed(m.change_1m)}"
            )

    if evidence.fedwatch:
        f = evidence.fedwatch
        probs = ", ".join(f"{k}bp: {v * 100:.0f}%" for k, v in sorted(f.probabilities.items()))
        parts.append(
            f"\n[FED] Next FOMC {f.meeting_date} ({f.days_to_meeting} days) | current target "
            f"{f.current_target_range} | market-implied probabilities: {probs} | "
            f"expected move {f.expected_move_bps:+.1f}bp (source: {f.source})"
        )

    if evidence.recent_events:
        parts.append("\n[RECENT DATA] (last 36h, actual vs forecast/previous)")
        for e in evidence.recent_events[:8]:
            parts.append(
                f"- {_ts_hm(e.ts)} {e.title} ({e.country}, {e.impact}): actual {e.actual or 'n/a'} "
                f"vs forecast {e.forecast or 'n/a'} (prev {e.previous or 'n/a'})"
            )

    parts.append("\n[UPCOMING EVENTS]")
    parts.append(events_table(evidence))

    n = evidence.news
    themes = ", ".join(f"{t.keyword}×{t.count}" for t in n.themes[:8]) or "none"
    parts.append(
        f"\n[NEWS / GEOPOLITICS] risk index {n.risk_index:.0f}/100 | active themes: {themes}"
    )
    for h in n.top_headlines[:6]:
        parts.append(f"- {h}")

    p = evidence.positioning
    if p.cot:
        cot_line = (
            f"\n[POSITIONING] CFTC COT ({p.cot.report_date}): managed-money net "
            f"{p.cot.managed_money_net:+,} contracts (long {p.cot.managed_money_long:,} / "
            f"short {p.cot.managed_money_short:,})"
        )
        if p.cot.net_change_1w is not None:
            cot_line += f", w/w change {p.cot.net_change_1w:+,}"
        parts.append(cot_line)
    if p.etf:
        parts.append(
            f"[ETF] {p.etf.fund} holdings {p.etf.tonnes:,.1f}t as of {p.etf.as_of} | "
            f"1d {_fmt_signed(p.etf.change_1d_tonnes, 1, 't')} | "
            f"1w {_fmt_signed(p.etf.change_1w_tonnes, 1, 't')}"
        )
    if not p.cot and not p.etf:
        parts.append("\n[POSITIONING] unavailable today")

    parts.append("\n[TECHNICALS]")
    for t in evidence.technicals:
        parts.append(
            f"- {t.timeframe}: trend {t.trend_direction} (strength {t.trend_strength:.2f}, "
            f"structure {t.structure}) | RSI {_fmt(t.rsi, 0)} | MACD hist {_fmt(t.macd_hist, 2)} | "
            f"ATR {_fmt(t.atr, 1)} | EMA20 {_fmt(t.ema_fast, 0)} / EMA50 {_fmt(t.ema_slow, 0)}"
            + (f" | last event: {t.last_structure_event}" if t.last_structure_event else "")
        )
    supports, resistances = levels_lines(evidence)
    parts.append("Key supports: " + (", ".join(supports) or "n/a"))
    parts.append("Key resistances: " + (", ".join(resistances) or "n/a"))

    if evidence.signal:
        sig = evidence.signal
        parts.append(
            f"\n[COMPOSITE SIGNAL] bias {sig.bias} | confidence {sig.confidence:.0f}/100 | "
            f"score {sig.overall_score:+.0f} | pillars: "
            + ", ".join(f"{pl.name} {pl.score:+.0f}" for pl in sig.pillars)
        )

    parts.append("\n[SCENARIOS] (use these probabilities and ranges verbatim)")
    parts.append(scenario_table(evidence.scenarios))

    if evidence.warnings:
        parts.append("\n[WARNINGS]")
        parts.extend(f"- {w}" for w in evidence.warnings)

    parts.append(
        "\nWrite the daily research note now, following the system instructions exactly."
    )
    return "\n".join(parts)


# --------------------------------------------------------------------------
# Writers
# --------------------------------------------------------------------------

class AnthropicResearchWriter(ResearchWriter):
    source = "llm"

    def __init__(self, api_key: str, model: str, max_tokens: int = 8000) -> None:
        from anthropic import AsyncAnthropic

        self._client = AsyncAnthropic(api_key=api_key)
        self._model = model
        self._max_tokens = max_tokens
        self._fallback = TemplateResearchWriter()

    async def write(self, evidence: OutlookEvidence) -> str:
        try:
            # Long-form output: stream to avoid HTTP timeouts, then collect.
            async with self._client.messages.stream(
                model=self._model,
                max_tokens=self._max_tokens,
                system=SYSTEM_PROMPT,
                thinking={"type": "adaptive"},
                messages=[{"role": "user", "content": evidence_to_prompt(evidence)}],
            ) as stream:
                response = await stream.get_final_message()
            if response.stop_reason == "refusal":
                logger.warning("outlook writer request refused; using template writer")
                return await self._fallback.write(evidence)
            text = "".join(
                block.text for block in response.content if block.type == "text"
            ).strip()
            if response.stop_reason == "max_tokens":
                logger.warning("outlook writer hit max_tokens; report may be truncated")
            if text:
                return text
        except Exception as exc:  # noqa: BLE001 - LLM outage must not block the outlook
            logger.warning("LLM outlook writing failed (%s); using template writer", exc)
        self.source = "template"
        return await self._fallback.write(evidence)


class TemplateResearchWriter(ResearchWriter):
    """Deterministic renderer: same sections, numbers straight from evidence."""

    source = "template"

    async def write(self, evidence: OutlookEvidence) -> str:
        e = evidence
        d = e.cross_asset.derived
        sig = e.signal
        bias = sig.bias if sig else "neutral"
        confidence = f"{sig.confidence:.0f}/100" if sig else "n/a"
        spot = e.spot
        supports, resistances = levels_lines(e)

        strap = {
            "bullish": "Constructive bias into today's session",
            "bearish": "Defensive bias into today's session",
            "neutral": "Two-way risk into today's session",
        }[bias]

        out: list[str] = [
            f"# XAU/USD Daily Outlook — {e.as_of_date}",
            f"*{strap}. Composite bias: **{bias}** (confidence {confidence}).*",
            "",
            SECTION_HEADINGS[0],
        ]

        bullets: list[str] = []
        if spot:
            bullets.append(
                f"**View: {bias.capitalize()}** (confidence {confidence}). Spot gold at "
                f"{spot.last:,.2f} ({_fmt_signed(spot.change_1d_pct, 2, '%')} on the day, "
                f"{_fmt_signed(spot.change_5d_pct, 1, '%')} on the week)."
            )
        if e.fedwatch:
            probs = sorted(e.fedwatch.probabilities.items(), key=lambda kv: -kv[1])
            top_move, top_p = probs[0] if probs else ("0", 0.0)
            move_txt = "hold" if top_move in ("0", "+0", "-0") else f"{top_move}bp move"
            bullets.append(
                f"Rates: fed funds futures put {top_p * 100:.0f}% on a {move_txt} at the "
                f"{e.fedwatch.meeting_date} FOMC ({e.fedwatch.days_to_meeting} days out); "
                f"expected move {e.fedwatch.expected_move_bps:+.1f}bp."
            )
        bullets.append(
            f"Geopolitical risk index {e.news.risk_index:.0f}/100"
            + (f"; dominant themes: {', '.join(t.keyword for t in e.news.themes[:3])}."
               if e.news.themes else "; quiet tape.")
        )
        if e.positioning.cot:
            bullets.append(
                f"Speculative positioning: managed-money net "
                f"{e.positioning.cot.managed_money_net:+,} contracts"
                + (f" ({e.positioning.cot.net_change_1w:+,} w/w)"
                   if e.positioning.cot.net_change_1w is not None else "")
                + "."
            )
        bullets.append(
            "Key levels: support " + (", ".join(supports[:2]) or "n/a")
            + " | resistance " + (", ".join(resistances[:2]) or "n/a") + "."
        )
        out += [f"- {b}" for b in bullets]

        out += ["", SECTION_HEADINGS[1], asset_table(e), ""]
        recap_extra = (
            f"Gold/silver ratio {_fmt(d.gold_silver_ratio, 1)}; 20-day realized vol "
            f"{_fmt(d.gold_realized_vol_20d, 1, '%')}; yesterday's move was a "
            f"{_fmt(d.gold_move_zscore_1d, 1)}σ event vs the trailing 60 days. "
            f"52-week range {_fmt(d.gold_52w_low, 0)}–{_fmt(d.gold_52w_high, 0)}."
        )
        out.append(recap_extra)

        out += ["", SECTION_HEADINGS[2]]
        if e.fedwatch:
            probs = ", ".join(
                f"{k}bp {v * 100:.0f}%" for k, v in sorted(e.fedwatch.probabilities.items())
            )
            out.append(
                f"Next FOMC decision **{e.fedwatch.meeting_date}** "
                f"({e.fedwatch.days_to_meeting} days). Current target "
                f"{e.fedwatch.current_target_range}. Market-implied outcome probabilities: "
                f"{probs} (expected move {e.fedwatch.expected_move_bps:+.1f}bp, "
                f"source {e.fedwatch.source})."
            )
        else:
            out.append("Fed pricing unavailable today.")
        if e.macro.indicators:
            out.append("")
            out.append("| Series | Level | 1W Δ | 1M Δ |")
            out.append("| --- | ---: | ---: | ---: |")
            for m in e.macro.indicators:
                unit = "" if m.unit == "index" else "%"
                out.append(
                    f"| {m.label} | {m.value}{unit} | {_fmt_signed(m.change_1w)} | "
                    f"{_fmt_signed(m.change_1m)} |"
                )
        if e.recent_events:
            out.append("")
            out.append("Recent releases:")
            for ev in e.recent_events[:6]:
                out.append(
                    f"- {ev.title} ({ev.country}): actual **{ev.actual or 'n/a'}** vs "
                    f"forecast {ev.forecast or 'n/a'} (prev {ev.previous or 'n/a'})"
                )
        out.append(
            f"\n20-day correlation of gold with the dollar index is "
            f"{_fmt(d.corr_gold_dxy_20d, 2)} and with the US 10-year yield "
            f"{_fmt(d.corr_gold_us10y_20d, 2)}; the usual inverse relationships "
            "remain the transmission channel for macro surprises."
        )

        out += ["", SECTION_HEADINGS[3]]
        out.append(
            f"The keyword-scored geopolitical risk index stands at "
            f"**{e.news.risk_index:.0f}/100** (12h half-life decay over the last 48h of "
            "Reuters-sourced headlines)."
        )
        if e.news.themes:
            out.append(
                "Active themes: "
                + ", ".join(f"{t.keyword} ({t.count})" for t in e.news.themes[:6]) + "."
            )
        for h in e.news.top_headlines[:5]:
            out.append(f"- {h}")

        out += ["", SECTION_HEADINGS[4]]
        cot = e.positioning.cot
        if cot:
            out.append(
                f"CFTC disaggregated COT ({cot.report_date}): managed money holds "
                f"{cot.managed_money_long:,} longs vs {cot.managed_money_short:,} shorts — net "
                f"**{cot.managed_money_net:+,} contracts**"
                + (f", a w/w change of {cot.net_change_1w:+,}" if cot.net_change_1w is not None else "")
                + (f"; open interest {cot.open_interest:,}" if cot.open_interest else "")
                + "."
            )
        etf = e.positioning.etf
        if etf:
            out.append(
                f"{etf.fund} holdings {etf.tonnes:,.1f}t as of {etf.as_of} "
                f"({_fmt_signed(etf.change_1d_tonnes, 1, 't')} d/d, "
                f"{_fmt_signed(etf.change_1w_tonnes, 1, 't')} w/w) — a proxy for Western "
                "investment demand."
            )
        if not cot and not etf:
            out.append("Positioning data is unavailable today; treat flow signals with caution.")

        out += ["", SECTION_HEADINGS[5]]
        for t in e.technicals:
            out.append(
                f"- **{t.timeframe}**: {t.trend_direction} trend (strength "
                f"{t.trend_strength:.2f}, structure {t.structure}); RSI {_fmt(t.rsi, 0)}, "
                f"MACD hist {_fmt(t.macd_hist, 2)}, ATR {_fmt(t.atr, 1)}"
                + (f"; last event {t.last_structure_event}" if t.last_structure_event else "")
                + "."
            )
        out.append("Support: " + (", ".join(supports) or "n/a"))
        out.append("Resistance: " + (", ".join(resistances) or "n/a"))

        out += ["", SECTION_HEADINGS[6], scenario_table(e.scenarios)]

        out += ["", SECTION_HEADINGS[7], events_table(e)]

        out += ["", SECTION_HEADINGS[8]]
        risk_lines = list(e.warnings) or []
        if not e.macro.indicators:
            risk_lines.append(
                "FRED macro series not configured — real-yield context is inferred from "
                "nominal yields only."
            )
        if not cot and not etf:
            risk_lines.append("No positioning data available for this report.")
        risk_lines.append(
            "Scenario probabilities are model-derived from the composite signal and "
            "event calendar; they are planning inputs, not forecasts."
        )
        out += [f"- {r}" for r in risk_lines]

        return "\n".join(out)


def build_research_writer(
    provider: str, api_key: str, model: str, max_tokens: int
) -> ResearchWriter:
    if provider == "anthropic" and api_key:
        try:
            return AnthropicResearchWriter(api_key, model, max_tokens)
        except Exception as exc:  # noqa: BLE001 - missing/broken SDK -> degrade
            logger.warning("failed to init Anthropic research writer (%s); using template", exc)
    return TemplateResearchWriter()
