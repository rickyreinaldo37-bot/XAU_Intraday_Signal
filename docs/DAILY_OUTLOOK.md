# Daily Outlook Agent

The daily outlook agent turns the Gold AI Terminal's live data feeds into a
client-ready **XAU/USD daily research note** and distributes it on a schedule.
It follows the same design philosophy as the intraday signal engine:

> **Numbers are deterministic; the LLM only writes prose.**
> Every figure in the report comes from a machine-assembled evidence pack.
> Claude turns that pack into an institutional-style note; if no API key is
> configured (or the API is down) a deterministic template writer produces
> the same report structure so publication never fails.

## Pipeline

```
                        ┌──────────────────────────────────────────────┐
 live data              │  EVIDENCE PACK (deterministic, archived)     │
 ─────────              │                                              │
 Yahoo daily closes ───▶│  cross-asset recap: gold, silver, DXY,       │
 (gold, silver, DXY,    │  UST 10Y/5Y, S&P 500, WTI, VIX + derived     │
  yields, SPX, WTI,     │  stats (ratios, realized vol, z-score,       │
  VIX; configurable)    │  correlations, ATR, 52-week range)           │
 FRED (optional key) ──▶│  real yields, breakevens, broad USD          │
 Fed funds futures ────▶│  FOMC date + implied move probabilities      │
 Economic calendar ────▶│  recent releases + 48h ahead (high/medium)   │
 Reuters via RSS ──────▶│  geopolitical risk index + themes            │
 CFTC COT ─────────────▶│  managed-money net positioning + w/w change  │
 SPDR GLD CSV ─────────▶│  ETF holdings tonnes + d/d, w/w flows        │
 Intraday engine ──────▶│  1d + 4h technicals, S/R map, composite      │
                        │  signal, scenario table (base/bull/bear)     │
                        └───────────────┬──────────────────────────────┘
                                        ▼
                    research writer (Claude claude-opus-4-8, streaming,
                    adaptive thinking │ deterministic template fallback)
                                        ▼
                    Markdown note (fixed 9-section structure + disclaimer)
                                        ▼
              ┌─────────────┬───────────┴──────┬──────────────┐
              ▼             ▼                  ▼              ▼
        DB archive     OUTLOOK_DIR        delivery        web UI
        (/api/outlook)  .md file copy     telegram/email/  /outlook
                                          webhook
```

## Report structure

Fixed section order (enforced for both writers so the UI, email and archive
render consistently):

1. **Executive Summary** — view, conviction, dominant drivers, key levels
2. **Market Recap** — cross-asset table + derived stats
3. **Macro, Rates & the Fed** — FOMC pricing, FRED series, recent releases
4. **Geopolitics & Safe-Haven Flows** — risk index, themes, headlines
5. **Positioning & Flows** — CFTC managed money, GLD holdings
6. **Technical Picture** — 1d/4h trend, momentum, S/R map
7. **Scenarios — Next 24 Hours** — base/bull/bear with probabilities,
   ranges, drivers and invalidation levels (model-derived, verbatim)
8. **Day Ahead — Key Events** — calendar table (UTC)
9. **Risks to the View** — warnings, data gaps, model caveats

A footer with generation time, per-section data sources and a compliance
disclaimer is always appended by the service, regardless of the writer.

## Scenario model

Deterministic (`app/analysis/scenarios.py`):

- Probabilities start at 25/50/25 and are tilted by the composite signal
  score (±20pts at |score|=100). A high-impact event inside 24h moves 10pts
  from the base case into the tails (event days are breakout days).
- Price bands anchor on the daily ATR(14) and the technical S/R map: the
  base range is the ATR band clipped to the nearest support/resistance; the
  bull/bear targets extend to the second resistance/support (or 2.4-2.8 ATR
  when no chart level exists — labelled "ATR-implied" in the drivers).

## Scheduling options

| Option | How | When to use |
| --- | --- | --- |
| In-app scheduler | `OUTLOOK_ENABLED=true` (default), `OUTLOOK_HOUR_UTC` / `OUTLOOK_MINUTE_UTC` / `OUTLOOK_WEEKDAYS_ONLY` | Backend runs 24/7 (docker compose). Skips the run if today's report already exists. |
| CLI + cron | `python -m app.outlook_cli` (`--no-deliver`, `--print`) | Any scheduler you already run. Exit code 0 on success. |
| GitHub Actions | `.github/workflows/daily-outlook.yml` (06:00 UTC Mon–Fri + manual dispatch) | Serverless. Reports also uploaded as build artifacts. |
| On demand | `POST /api/outlook/generate {"deliver": bool}` or the **Generate now** button on `/outlook` | Ad-hoc refresh intraday. UI defaults to *no delivery* so previews never spam clients. |

## Delivery channels

Configured via env; any subset. Failures are recorded per channel in the
archive and never abort the report.

- **Telegram** — summary message + full `.md` attached as a document, per
  chat ID (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_IDS`).
- **Email (SMTP)** — multipart: plain Markdown + rendered HTML
  (`SMTP_*`, `OUTLOOK_EMAIL_TO`).
- **Webhook** — JSON POST (`OUTLOOK_WEBHOOK_URL`); bridge into Slack,
  Notion, a client portal, etc.

## API

```
GET  /api/outlook/latest        full latest report (markdown + evidence)
GET  /api/outlook/history       archive list (id, date, writer, trigger)
GET  /api/outlook/{id}          one archived report
GET  /api/outlook/status        scheduler state, next run, channels
POST /api/outlook/generate      {"deliver": false} -> generate now
```

## Data sources & honest limitations

| Input | Source | Notes |
| --- | --- | --- |
| Cross-asset daily closes | Yahoo chart API (no key) | Futures/index proxies (GC=F, DX-Y.NYB, ^TNX...). Universe configurable via `OUTLOOK_UNIVERSE`. |
| Real yields / breakevens / broad USD | FRED (free key) | Published with a 1-day lag; omitted when `FRED_API_KEY` is empty. |
| Fed pricing | 30-day fed funds futures (same engine as the FedWatch panel) | CME's published methodology; paste official numbers via `FEDWATCH_STATIC_JSON` for exactness. |
| COT positioning | CFTC public Socrata API (no key) | Weekly (Friday release, Tuesday data). Managed-money category, COMEX gold. |
| ETF flows | SPDR GLD archive CSV | Unofficial but long-stable URL; disable with `GLD_HOLDINGS_URL=""`. |
| Geopolitics | Reuters headlines via Google News RSS | Keyword-scored index — a proxy, not a curated feed. Swap feeds via `NEWS_FEEDS`. |
| Calendar | TradingView → ForexFactory fallback | Same chain as the terminal. |

Every source degrades gracefully: a missing input becomes an explicit line in
"Risks to the View" instead of a crash or a silently invented number.

## Compliance

The generated note is decision support, **not investment advice**. A fixed
disclaimer is appended server-side to every report; the writer prompt forbids
performance promises and trade instructions. Distribution remains the
operator's regulatory responsibility.
