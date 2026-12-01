# Technical analysis

This implementation completes the technical-analysis increment (phases 1–2). At the time of this increment, fundamentals were deferred. Financial storage, SEC ingestion, metrics, and a financial dashboard have since been implemented; see [fundamental analysis](fundamental-analysis.md). Technical/fundamental `/ask` routing and daily-report enrichment remain deferred. Existing news research, quantitative calculations, alert eligibility, and email automation are unchanged.

## Architecture and history

`backend/technical.py` computes indicators on demand from PostgreSQL. `/technical/{ticker}` reads stored data without requiring a successful provider refresh. The existing refresh scheduler populates prices. The plain JavaScript/SVG dashboard adds a dedicated Technical Analysis section, with keyboard-focusable candlesticks, native tooltips, range controls, overlays, volume, RSI, MACD, metrics and event history. No CDN, chart-library dependency, or AI request is required.

Live ingestion initially downloads `2y`. The additive `price_history_state` table records the successful backfill timestamp and coverage start atomically with price and observation upserts. Subsequent requests fetch from the latest stored date minus seven calendar days. After 30 days, a full two-year reconciliation occurs, including for short-history IPOs. A historical overlapping OHLC/volume revision or reported split triggers immediate full reconciliation. Provider failures do not advance state or overwrite valid prices. Equity batches remain atomic; benchmark failures remain independent. Existing lock and stale-observation protections still apply. Stored history supplies warm-up for legacy 7/30-session calculations, but context-only rows are not re-stamped or rewritten. The historical fixture is unchanged.

Run `python -m backend.init_db` before starting an upgraded API against an existing database. The original technical increment used `Base.metadata.create_all` for an additive upgrade: it creates the new state table without altering old columns, deleting records, or replacing volumes. The current fundamental increment supersedes this process with verified versioned migrations before ingestion. This increment needs no destructive schema migration; the current versioned upgrade and backup procedure is documented in [fundamental analysis](fundamental-analysis.md).

## Price basis and corporate actions

All indicators consistently use the stored Yahoo `auto_adjust=False` Open/High/Low/Close and provider volume. Yahoo normally adjusts these prices for splits; they are not dividend-adjusted. `Adj Close` is never mixed with unadjusted OHLC. Splits/revisions detected in the overlap cause a full refresh before commit, preventing a splice of different price bases. Technical queries exclude history older than the last coherent backfill coverage. Cash dividends can still produce price gaps and affect indicators; these are price indicators, not total-return statistics. Provider errors in split reporting are not independently corrected. Monthly reconciliation covers corrections outside the overlap, with possible delay. Old records are retained.

Provider conventions: [yfinance price-history API](https://ranaroussi.github.io/yfinance/reference/yfinance.price_history.html) and [yfinance adjustment discussion](https://github.com/ranaroussi/yfinance/issues/687). The existing price-return calculation and historical backtest are unchanged.

## Formulas and minimum observations

All windows count NASDAQ trading sessions, including early closes. Missing exchange sessions are explicitly reindexed; no forward filling. Nonfinite/nonpositive OHLC, negative volume, or inconsistent high/low invalidates the entire candle. Invalid rows reset recursive smoothing and OBV. Zero volume is valid. Ratios with undefined denominators are null. No future bars or centered windows are used.

| Output | Definition | Minimum consecutive valid sessions |
|---|---|---|
| SMA 20/50/100/200 | Arithmetic mean of the last n closes | n |
| EMA 12/26/50/200 | First n closes seed an SMA; then E(t)=E(t−1)+2/(n+1)×(C(t)−E(t−1)) | n |
| MA distance % | 100×(close/average−1), for every SMA/EMA | Same as average |
| RSI 14 | 100×G/(G+L), G/L are Wilder means of positive/negative close changes | 15 closes / 14 changes |
| MACD | EMA12−EMA26 | 26 |
| MACD signal/histogram | SMA-seeded EMA9 of MACD; histogram=MACD−signal | 34 |
| Bollinger middle/upper/lower | SMA20 ± 2×population standard deviation (`ddof=0`) | 20 |
| ATR 14 | Wilder mean of max(H−L, abs(H−previous C), abs(L−previous C)) | 15 (first bar has no true range) |
| +DI / −DI 14 | 100×Wilder mean of +DM or −DM / ATR; +DM=upward high change if positive and greater than downward low change; −DM analogous; ties=0 | 15 |
| ADX 14 | Wilder mean of 100×abs(+DI−−DI)/(+DI+−DI) | 28, provided DX is defined |
| OBV | Start at 0; add/subtract today's volume for higher/lower close; unchanged close adds 0 | 1; restarts at 0 after gaps |
| 52-week high/low | Maximum high/minimum low over 252 sessions, a trading-year approximation | 252 |
| Support/resistance 20 | Minimum low/maximum high of the preceding 20 sessions, excluding today | 21 |

Wilder smoothing seeds with the first n consecutive valid inputs, then uses `previous + (current−previous)/n`. RSI is 100 with gains and no losses, 0 with losses and no gains, and null if both are zero. ATR can be zero; undefined DI/DX/ADX remain null instead of inventing trend strength. RSI methodology reference: [TradingView RSI](https://www.tradingview.com/support/solutions/43000502338-relative-strength-index-rsi/).

Events are transitions from <=0 to >0 or >=0 to <0 of the difference between SMA20/SMA50, SMA50/SMA200, EMA12/EMA26, MACD/signal, or RSI/30 and RSI/70. Equality alone is not an event; missing prior values cannot create an event. Each event has a session-status label. Support/resistance estimates are historical rolling extrema, not statistically validated price barriers.

Relative volume, annualized volatility, benchmark performance, and return Z-scores are reused through the existing quantitative report, attached under `quantitative_context`. They retain their original definitions and universe-wide response shape.

## API and temporal semantics

```text
GET /technical/AAPL
GET /technical/NVDA?start=2026-01-01&end=2026-06-30
GET /technical/MSFT?cutoff=2026-06-30T20:00:00Z
```

Only monitored symbols and SPY/QQQ are allowed. `start` filters presentation after warm-up; `end` caps the requested session range. `cutoff` must be timezone-aware and not in the future; an explicit cutoff excludes sessions whose exchange close is later than the cutoff. Query work is bounded to 1,500 stored rows. Responses include latest values, historical series, observations, events, methodology, coverage/missing-session counts, freshness, refresh state, and quantitative context. Missing values serialize as JSON null.

This is **session-date replay of current stored provider history, not a vintage point-in-time database**. Later historical revisions can appear in earlier analysis. No claim is made that a currently stored observation was available at a historical cutoff. A historical intraday candle cannot be reconstructed and is excluded. Use a future versioned-price store if true as-known-at-the-time research is required.

Completed requires a fetch-start observation timestamp at or after exchange close and close before the analysis boundary. A known earlier observation is provisional. Missing provenance is unknown (including the bundled demo fixture); unknown is not silently promoted to completed. Fetch timestamps are not exchange ticks or a guarantee against delayed provider bars. Freshness compares the latest returned session with the current calendar's latest completed session, so a historical selection is marked historical/stale.

## Operation and manual checks

No new API key or private `.env` change is needed. Keep live and demo projects separate. To upgrade the existing local environment yourself:

```bash
docker compose -p stock-review build api ingest
docker compose -p stock-review run --rm --no-deps api python -m backend.init_db
docker compose -p stock-review up -d --no-deps api
```

To run the offline demo:

```bash
docker compose -p portfolio-demo --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml up --build -d --wait api
```

Visit `http://localhost:18002/dashboard`. In Technical Analysis select AAPL, enable SMA20 and Bollinger Bands, change the dates, and inspect candles with mouse or keyboard. Check the RSI and MACD panels and expandable event/methodology sections. Select SPY/QQQ to inspect benchmarks. For insufficient history, SMA200 and the 252-session range should show unavailable, not an extrapolated value. The demo deliberately retains its original short historical fixture; it does not download two-year data. For live use visit the configured API port (default 8000); initial backfill may take longer than subsequent refreshes.

Use the technical API for indicator questions in this increment. `/ask` technical intent routing and Learning/Research modes are not implemented yet; existing supported questions such as “Compare AAPL with SPY” still use the existing quantitative path. Fundamental metrics are now available through the separate financial APIs and workspace described in [fundamental analysis](fundamental-analysis.md).

Indicators describe price behavior, lag changes, and can disagree. Overbought/oversold readings are not forecasts. Crossovers may repeatedly reverse. ATR is a magnitude measure, ADX is directionless, OBV is start-dependent, and rolling ranges are not guaranteed support. This workspace does not produce a buy/sell score.

## Verification commands

Use a **disposable** PostgreSQL database configured to UTC (matching CI):

```bash
python -m pip install -r requirements.txt
TEST_DATABASE_URL=postgresql://TEST_USER:TEST_PASSWORD@localhost:5432/TEST_DB python -m pytest -q
python -m scripts.backtest_signals --output /tmp/backtest-check.json
cmp data/processed/backtest_metrics.json /tmp/backtest-check.json
docker compose --env-file .env.example --profile automation config --quiet
docker compose --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml config --quiet
python -m scripts.smoke_test --base-url http://localhost:18002
```

The optional `scripts/check_technical_dashboard.cjs` browser harness requires Node 20+ and Playwright/Chromium. Install them into a temporary directory rather than changing application dependencies:

```bash
npm install --prefix /tmp/market-technical-browser playwright
PLAYWRIGHT_BROWSERS_PATH=/tmp/market-technical-browser/browsers node /tmp/market-technical-browser/node_modules/playwright/cli.js install chromium
NODE_PATH=/tmp/market-technical-browser/node_modules PLAYWRIGHT_BROWSERS_PATH=/tmp/market-technical-browser/browsers TEST_BASE_URL=http://localhost:18002 node scripts/check_technical_dashboard.cjs
```

This harness uses the original offline fixture's dates. It verifies chart rendering, overlay controls, date/cutoff filtering, keyboard labels, mobile width, and JavaScript errors.

Suggested commit message: `feat: add technical analysis workspace and incremental price history`

## Verified results — November 30, 2026

- Full pytest suite: **192 passed, 0 skipped**, including PostgreSQL integration and additive-upgrade tests, in 74.27 seconds. Two upstream Starlette/AnyIO test-client deprecation warnings remain.
- PostgreSQL verification used a newly initialized, isolated PostgreSQL 14 database under `/tmp`, with UTC configured to match CI. The initial run had four timezone assertion failures before that environment correction; no existing test assertion was weakened.
- Backtest output matched the committed JSON byte-for-byte: −0.6962% net return, −0.2165 Sharpe, 123 execution sessions, 85 trades, −4.3023% maximum drawdown. The historical fixture and metrics files were not modified.
- Live/automation and offline-demo Docker Compose configurations passed `config --quiet`. No application image build or container deployment was performed in this increment; runtime checks used the local Python environment and isolated PostgreSQL, not the existing stock-review environment.
- Offline ingestion loaded the original 620 equity rows plus existing benchmark fixtures. Extended HTTP smoke checks passed, including the technical endpoint and unavailable long-term values.
- Chromium browser verification passed: four chart panels, overlays, date filtering, historical intraday cutoff, keyboard candle labels, mobile layout, and no JavaScript errors.
- Python compilation, Node 20 JavaScript syntax checking, `pip check`, and `git diff --check` passed.
- No live Yahoo retrieval, Groq/Tavily call, email, commit, push, deployment, private `.env` edit, or existing-volume deletion was performed. Provider behavior was mocked in automated tests.

Changed files: `backend/technical.py`, `backend/main.py`, `backend/models.py`, `backend/static/dashboard.html`, `scripts/fetch_data.py`, `scripts/smoke_test.py`, `scripts/check_technical_dashboard.cjs`, `tests/test_technical.py`, `tests/test_api.py`, `tests/test_database_integration.py`, `README.MD`, and this document.

Next phase: introduce versioned migrations and normalized fundamental observations with SEC filing provenance, explicit accounting periods, restatement handling, persistent provider caching, and deterministic point-in-time tests before adding financial ratios or AI explanations.
