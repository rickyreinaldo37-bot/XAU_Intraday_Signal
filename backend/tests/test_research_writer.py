from __future__ import annotations

import asyncio

from app.ai.research_writer import (
    SECTION_HEADINGS,
    TemplateResearchWriter,
    asset_table,
    evidence_to_prompt,
    scenario_table,
)
from app.schemas.calendar import EconomicEvent
from app.schemas.fedwatch import FedWatchOutlook
from app.schemas.outlook import (
    AssetSnapshot,
    CotReport,
    CrossAssetSnapshot,
    DerivedStats,
    EtfHoldings,
    KeyLevel,
    MacroIndicator,
    MacroIndicators,
    NewsBrief,
    NewsTheme,
    OutlookEvidence,
    PositioningSnapshot,
    Scenario,
    TechnicalBrief,
)
from app.schemas.signal import PillarScore, SignalResult

NOW = 1_770_000_000


def make_evidence() -> OutlookEvidence:
    gold = AssetSnapshot(
        symbol="GC=F", label="Gold (COMEX front month)", unit="usd",
        last=2685.5, change_1d=14.5, change_1d_pct=0.55,
        change_5d_pct=1.8, change_1m_pct=3.2, as_of_ts=NOW,
    )
    tnx = AssetSnapshot(
        symbol="^TNX", label="US 10Y Treasury yield", unit="pct_yield",
        last=4.21, change_1d=-0.06, change_1d_pct=-1.4,
        change_5d_pct=-2.0, change_1m_pct=-3.0, as_of_ts=NOW,
    )
    return OutlookEvidence(
        as_of_ts=NOW,
        as_of_date="2026-07-15",
        spot=gold,
        cross_asset=CrossAssetSnapshot(
            assets=[gold, tnx],
            derived=DerivedStats(
                gold_silver_ratio=85.2, gold_realized_vol_20d=14.3,
                gold_move_zscore_1d=1.2, corr_gold_dxy_20d=-0.62,
                corr_gold_us10y_20d=-0.41, gold_atr_14d=31.0,
                gold_52w_high=2790.0, gold_52w_low=2310.0,
            ),
            source="fixture",
        ),
        macro=MacroIndicators(
            indicators=[
                MacroIndicator(series_id="DFII10", label="US 10Y real yield (TIPS)",
                               value=1.82, as_of="2026-07-14", change_1w=-0.05, change_1m=-0.11),
            ],
            source="fixture",
        ),
        fedwatch=FedWatchOutlook(
            meeting_date="2026-07-29", days_to_meeting=14,
            current_target_range="3.50-3.75",
            probabilities={"-25": 0.62, "0": 0.38},
            expected_move_bps=-15.5, implied_post_meeting_rate=3.47,
            source="fedfunds", as_of_ts=NOW,
        ),
        recent_events=[
            EconomicEvent(title="CPI y/y", country="USD", ts=NOW - 7200, impact="high",
                          actual="2.6%", forecast="2.7%", previous="2.8%"),
        ],
        upcoming_events=[
            EconomicEvent(title="Retail Sales m/m", country="USD", ts=NOW + 21600,
                          impact="high", forecast="0.3%", previous="0.1%"),
        ],
        news=NewsBrief(
            risk_index=42.0,
            themes=[NewsTheme(keyword="sanctions", count=3, weight=5.0)],
            top_headlines=["US weighs new sanctions package (Reuters)"],
            source="fixture",
        ),
        positioning=PositioningSnapshot(
            cot=CotReport(report_date="2026-07-07", managed_money_long=178400,
                          managed_money_short=42100, managed_money_net=136300,
                          net_change_1w=8650, open_interest=452000),
            etf=EtfHoldings(as_of="2026-07-14", tonnes=902.4, change_1d_tonnes=1.7,
                            change_1w_tonnes=6.3),
        ),
        technicals=[
            TechnicalBrief(timeframe="1d", last_price=2685.5, trend_direction="up",
                           trend_strength=0.7, structure="HH/HL", rsi=61.0, macd_hist=2.1,
                           atr=31.0, ema_fast=2650.0, ema_slow=2600.0,
                           last_structure_event="BOS bullish @ 2,660"),
        ],
        key_levels=[
            KeyLevel(price=2700.0, kind="resistance", timeframe="1d", strength=0.8, touches=3),
            KeyLevel(price=2650.0, kind="support", timeframe="1d", strength=0.7, touches=4),
        ],
        scenarios=[
            Scenario(name="Base", probability=0.50, price_low=2655, price_high=2700,
                     drivers=["No fresh catalyst"]),
            Scenario(name="Bull", probability=0.30, price_low=2700, price_high=2760,
                     drivers=["Dovish repricing"], invalidation="Close below 2,655"),
            Scenario(name="Bear", probability=0.20, price_low=2590, price_high=2650,
                     drivers=["Hawkish surprise"], invalidation="Close above 2,700"),
        ],
        signal=SignalResult(
            ts=NOW, bias="bullish", confidence=62.0, overall_score=28.0,
            pillars=[PillarScore(name="technical", score=45.0, weight=0.4, coverage=1.0,
                                 evidence=["Uptrend"]),
                     PillarScore(name="fed", score=31.0, weight=0.2, coverage=1.0,
                                 evidence=["Cut priced"])],
            warnings=["High-impact event in 6h: Retail Sales"],
        ),
        warnings=["High-impact event in 6h: Retail Sales"],
        data_sources={"cross_asset": "fixture", "news": "fixture"},
    )


def test_template_writer_renders_all_sections():
    report = asyncio.run(TemplateResearchWriter().write(make_evidence()))
    for heading in SECTION_HEADINGS:
        assert heading in report, heading
    assert report.startswith("# XAU/USD Daily Outlook — 2026-07-15")


def test_template_writer_uses_evidence_numbers():
    report = asyncio.run(TemplateResearchWriter().write(make_evidence()))
    assert "2,685.50" in report            # spot
    assert "62/100" in report              # confidence
    assert "136,300" in report or "+136,300" in report  # COT net
    assert "902.4" in report               # GLD tonnes
    assert "50%" in report and "30%" in report and "20%" in report  # scenario probs
    assert "Retail Sales" in report        # upcoming event
    assert "2,650" in report and "2,700" in report      # key levels


def test_asset_table_formats_yields_in_bp():
    table = asset_table(make_evidence())
    assert "| US 10Y Treasury yield | 4.21% | -6 bp |" in table
    assert "| Gold (COMEX front month) | 2,685.50 | +0.55% |" in table


def test_scenario_table_shows_probabilities_and_ranges():
    table = scenario_table(make_evidence().scenarios)
    assert "| Base | 50% | 2,655–2,700 |" in table
    assert "Close below 2,655" in table


def test_evidence_prompt_contains_all_blocks():
    prompt = evidence_to_prompt(make_evidence())
    for marker in ("[SPOT]", "[CROSS-ASSET]", "[MACRO SERIES]", "[FED]", "[RECENT DATA]",
                   "[UPCOMING EVENTS]", "[NEWS / GEOPOLITICS]", "[POSITIONING]",
                   "[TECHNICALS]", "[COMPOSITE SIGNAL]", "[SCENARIOS]", "[WARNINGS]"):
        assert marker in prompt, marker
    assert "-25bp: 62%" in prompt
    assert "managed-money net +136,300" in prompt
    assert "w/w change +8,650" in prompt
