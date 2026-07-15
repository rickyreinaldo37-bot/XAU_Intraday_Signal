# Gold AI Terminal

AI-powered **intraday decision support and daily research for XAU/USD (gold)**. The terminal
aggregates four information pillars — live technicals, US macro releases, Fed rate
expectations, and Reuters-sourced geopolitical news — scores each one deterministically,
fuses them into a **bullish / bearish / neutral bias with a 0–100 confidence score**, and
explains every conclusion with evidence. On top of the intraday engine, a **daily outlook
agent** assembles a cross-asset evidence pack (real yields, DXY, positioning, ETF flows,
scenarios) and publishes an institutional-style **daily market outlook** to your clients via
Telegram, email or webhook. Claude writes the prose; the numbers never come from the LLM.

> ⚠️ **This is decision support, not an autotrader.** The application never executes trades,
> never connects to a broker, and never guarantees profitability. Nothing it produces is
> financial advice.

The original product requirements document lives in [`docs/PRD.md`](docs/PRD.md).

## What you get

| Module | What it does |
| --- | --- |
| **Dashboard** | Live TradingView chart (streams OANDA:XAUUSD in your browser) + an in-house analysis chart that draws the engine's S/R levels, EMA20/50, BOS/CHoCH markers, order blocks and fair-value gaps |
| **Technical engine** | Fractal swings → trend (HH/HL structure + EMA alignment), clustered support/resistance, Break of Structure / Change of Character, order blocks (displacement-based, with mitigation tracking), FVGs, RSI/MACD/ATR |
| **Economic calendar** | TradingView calendar (actual/forecast/previous + importance) with ForexFactory fallback and an InvestingLive adapter slot; USD releases are scored for their gold impact (hot CPI → bearish, rising unemployment → bullish, …) |
| **FedWatch module** | Next-FOMC rate-move probabilities derived from 30-day Fed Funds futures using CME's published methodology, with a manual-override slot for pasting official CME FedWatch numbers |
| **News intelligence** | Reuters headlines via Google News RSS (configurable feeds), keyword-scored into a 0–100 geopolitical risk index with 12-hour half-life decay |
| **AI decision engine** | Weighted fusion of the four pillar scores → bias + confidence; disagreement between pillars and missing data lower confidence; imminent high-impact events cap it and raise a warning |
| **AI narration** | Claude (via the `anthropic` SDK) turns the deterministic evidence into a short trader brief; a template narrator takes over automatically when no API key is configured |
| **Daily outlook agent** | Scheduled, client-facing XAU/USD research note: cross-asset recap (silver, DXY, UST yields, S&P 500, WTI, VIX), FRED real yields/breakevens, Fed pricing, geopolitical themes, CFTC COT + GLD flows, technical map, and a probability-weighted base/bull/bear scenario table — written by Claude (deterministic template fallback), archived, and delivered via Telegram / SMTP email / webhook. See [`docs/DAILY_OUTLOOK.md`](docs/DAILY_OUTLOOK.md) |
| **Trade planner** | Converts the current signal into a plan skeleton: entry (market or OB pullback), structure-based stop with ATR buffer, TP at the next level with a 1.5R minimum, position size from your account/risk settings |
| **Journal** | Trade log with automatic PnL/R computation, win rate, expectancy, profit factor, max drawdown and an equity curve |
| **Settings** | Pillar weights, confidence threshold, account size and risk % — editable at runtime |

## Architecture

```
frontend/  Next.js 14 + TypeScript + SWR + lightweight-charts (dark terminal UI)
backend/   FastAPI + Pydantic v2
  app/providers/   swappable data sources (price, calendar, fedwatch, news,
                   cross-asset market data, COT/ETF positioning)
  app/analysis/    pure analytics (technicals, cross-asset stats, scenarios)
  app/scoring/     pillar scorers + fusion (fully unit-tested)
  app/ai/          Claude narration + daily research writer, deterministic fallbacks
  app/delivery/    outlook delivery channels (telegram, SMTP email, webhook)
  app/services/    orchestration, caching, planner, journal stats, outlook agent
  app/routers/     REST API (/api/...)
  app/outlook_cli.py  cron/CI entrypoint: python -m app.outlook_cli
  tests/           136 pytest tests for all analytical logic
docker-compose.yml PostgreSQL + Redis + backend + frontend
.github/workflows/daily-outlook.yml  serverless daily publication (optional)
```

Every external source sits behind a provider interface selected by environment variables, so
any of them can be swapped without touching analytics or UI. All providers degrade gracefully:
if a source is unreachable the pillar reports zero coverage (dampening confidence) instead of
breaking the app, and calendar/fedwatch providers fall through a chain of alternatives.

## Quick start (Docker)

```bash
cp .env.example .env          # add ANTHROPIC_API_KEY for Claude narration (optional)
docker compose up --build
```

- Frontend: http://localhost:3000
- API docs (OpenAPI): http://localhost:8000/docs

## Quick start (local dev, no Docker)

Backend (Python 3.11+):

```bash
cd backend
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

Frontend (Node 18+):

```bash
cd frontend
npm install
npm run dev        # http://localhost:3000
```

No database or Redis needed locally — SQLite and an in-memory cache are the defaults.

Run the test suite:

```bash
cd backend && python -m pytest
```

### Offline / demo mode

Run the entire stack with zero network access (synthetic candles + fixture data):

```bash
PRICE_PROVIDER=synthetic CALENDAR_PROVIDER=fixture FEDWATCH_PROVIDER=fixture \
NEWS_PROVIDER=fixture LLM_PROVIDER=none MACRO_MARKET_PROVIDER=fixture \
POSITIONING_PROVIDER=fixture uvicorn app.main:app --port 8000
```

## Daily client outlook

The outlook agent publishes a full research note every day (default 06:00 UTC,
Mon–Fri) and delivers it to any subset of Telegram / SMTP email / webhook —
see [`docs/DAILY_OUTLOOK.md`](docs/DAILY_OUTLOOK.md) for the pipeline, the
scenario model, and every configuration knob.

```bash
# one-off from the shell (respects all .env configuration)
cd backend && python -m app.outlook_cli --print          # generate + deliver
cd backend && python -m app.outlook_cli --no-deliver     # dry run

# or on-demand via the API / the /outlook page in the UI
curl -X POST localhost:8000/api/outlook/generate \
  -H 'content-type: application/json' -d '{"deliver": false}'
```

Three ways to schedule it: the built-in scheduler (`OUTLOOK_ENABLED=true`,
default), your own cron calling the CLI, or the included GitHub Actions
workflow (`.github/workflows/daily-outlook.yml`).

## Data sources & honest limitations

| Requirement | How it's implemented | Notes |
| --- | --- | --- |
| **TradingView** | Free Advanced Chart widget on the dashboard streams real-time XAU/USD directly in your browser. The analysis engine uses its own feed (below) because TradingView has no public data API, and the widget cannot be drawn on programmatically — which is why the second chart tab (TradingView's open-source `lightweight-charts`) renders the engine's levels/zones. Swapping in the licensed TradingView Charting Library later only touches one component. |
| Price feed for analysis | `yahoo` (GC=F futures or XAUUSD=X, no key — default), `twelvedata` (true spot XAU/USD, free key), or `synthetic` | Set `PRICE_PROVIDER` |
| **InvestingLive calendar** | InvestingLive doesn't expose a public JSON API, so the default calendar is TradingView's economic-calendar endpoint (includes actual/forecast/impact) with ForexFactory's weekly JSON as fallback. A ready adapter (`CALENDAR_PROVIDER=investinglive` + `INVESTINGLIVE_CALENDAR_URL`) accepts any conforming JSON feed once you have access. |
| **CME FedWatch** | CME doesn't offer a free FedWatch API. The default provider recomputes the probabilities from 30-day Fed Funds futures (ZQ) prices — the same methodology CME documents. For exact official numbers, paste them into `FEDWATCH_STATIC_JSON`. Keep `FED_TARGET_RANGE` current after each FOMC decision, and `FOMC_MEETINGS` when the Fed publishes new calendars. |
| **Reuters news** | Reuters retired public RSS; headlines are pulled through Google News RSS queries scoped to `reuters.com` (geopolitics + gold/macro). Any RSS/Atom feeds can be substituted via `NEWS_FEEDS` — e.g. a paid Reuters/Refinitiv feed drops straight in. |
| **LLM** | Claude via the official `anthropic` SDK (`ANTHROPIC_MODEL`, default `claude-opus-4-8`). The LLM only narrates; scores and plans are deterministic and keep working with `LLM_PROVIDER=none`. |

## How the signal is computed

1. **Technical pillar (default weight 0.40)** — trend direction/strength (±40), latest
   BOS/CHoCH (±25), RSI + MACD momentum (±20), price location vs. unmitigated order blocks (±15).
2. **Fed pillar (0.20)** — expected move for the next FOMC decision in bps × −2
   (a fully priced 25bp cut ≈ +50 for gold).
3. **Macro pillar (0.20)** — for each recent USD release: normalised surprise × indicator's
   gold-sensitivity sign × impact weight × recency decay (12h half-life).
4. **News pillar (0.20)** — keyword-scored geopolitical risk index (0–100) mapped to 0…+70;
   sustained de-escalation headlines can push it mildly negative.
5. **Fusion** — coverage-weighted average → bias (±15 threshold); confidence = |score| × 1.25,
   scaled down by pillar disagreement and missing data, and **capped at 55 when a high-impact
   event is due within 2 hours** (with an explicit warning) and at 40 on stale price data.

Weights are editable in Settings; the per-pillar evidence behind every number is shown in the
UI and passed verbatim to the narrator.

## API surface

`GET /api/market/price · /api/market/candles · /api/analysis/technical · /api/calendar ·
/api/fedwatch · /api/news · /api/signal · /api/signal/history · /api/plans/suggest ·
/api/outlook/latest · /api/outlook/history · /api/outlook/status` plus
`POST /api/outlook/generate` and CRUD for `/api/plans`, `/api/journal` (+`/stats`) and
`/api/settings`. Interactive docs at `/docs`.

## Roadmap alignment (PRD)

- ✅ Phase 1 – Dashboard + TradingView
- ✅ Phase 2 – Technical engine
- ✅ Phase 3 – Economic calendar + FedWatch
- ✅ Phase 4 – Reuters news + AI reasoning
- ✅ Phase 5 – Journal + planner + analytics
- ✅ Phase 5.5 – Daily client outlook agent (cross-asset evidence pack, scheduled
  research note, Telegram/email/webhook delivery)
- ◻️ Phase 6 – Polish & deployment hardening (auth, alembic migrations, websockets,
  multi-timeframe confluence, backtesting the scoring weights)

## Disclaimer

This software is provided for research and education. Markets involve substantial risk of
loss. The authors and contributors accept no liability for trading decisions made with or
without this tool.
