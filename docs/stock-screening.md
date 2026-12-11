# Deterministic stock screening

The screener reads existing services without ingestion, provider calls, model
calls, schema changes or a fifth agent. `backend/screening.py` combines allowlisted
fundamental, technical and quantitative observations. Four specialists remain;
the screen supplies explicit research candidates, never an investment score.

## Universes and provenance

`watchlist` means current stored monitored equities (maximum 20). `custom` is an
explicit subset of those symbols. `demo` is one clearly fictional DEMO company,
available only in DATA_MODE=demo, with fictional prices and DEMO_BENCH. It does
not synthesize financial data for real companies or alter existing price fixtures.
Universe metadata names its source and read time. Historical effective membership
is unknown and returned as null. Historical screens are current-universe
retrospectives and can have survivorship bias. No broad US, sector or historical
index membership dataset is claimed. A future universe adapter must supply a
documented source, effective dates and reliable sector classifications; unsupported
universe/sector inputs are rejected today.

Rows include company identity, actual values, units, observation/session dates,
financial periods/currency, source observation IDs and relevant source rows,
retrieval/refresh state, technical parameters and versions, risk windows/benchmark,
per-condition comparisons and explicit unavailability reasons. Snapshot SHA256
identifies request, resolved cutoff, membership, methodology and computed rows;
pagination does not change identity. It is a reproducibility fingerprint, not a
persisted vintage snapshot or immutable provider archive.

Each needed domain is evaluated once per company; risk is batched across stored
equities. Unselected domains are not calculated. Existing fundamental ratios
remain authoritative, including positive denominator requirements and no fabricated
historical Yahoo quote. Negative/undefined P/E is never a cheap positive multiple.
Current-only valuation multiples require a current quote; absence stays null.
Reporting periods and units stay separate, with period/currency warnings and no
automatic exchange-rate conversion. Sector-specific accounting remains a concern.

## API

```text
GET  /screening/metrics
GET  /screening/universes
GET  /screening/presets
POST /screening/search
POST /screening/history
```

Example request (works entirely from stored observations):

```json
{
  "universe": "custom",
  "tickers": ["AAPL", "MSFT"],
  "period": "ttm",
  "currency": "USD",
  "benchmark": "SPY",
  "sessions": 21,
  "window": 60,
  "combine": "and",
  "groups": [{"combine": "and", "conditions": [
    {"metric": "fundamental.revenue_growth_yoy", "op": "gt", "value": 0},
    {"metric": "technical.above_sma_200", "op": "eq", "value": true}
  ]}],
  "columns": ["fundamental.revenue_growth_yoy", "technical.rsi_14", "risk.beta"],
  "sort": "fundamental.revenue_growth_yoy",
  "descending": true,
  "offset": 0,
  "limit": 10,
  "include_excluded": true
}
```

Optional aware `cutoff` is capped by validation to the present. Financial period
is annual/quarterly/TTM. Operators are `gt,gte,lt,lte,eq,between` with inclusive
between bounds and an additional numeric `upper`. Boolean metrics accept only
`eq` and literal true/false. Unknown metrics, arbitrary SQL, extra fields,
nonfinite numbers, numeric booleans and coerced numeric strings are rejected.
At most four groups, ten conditions/group, twenty total conditions, twenty columns,
twenty companies and twenty rows/page. Ticker order breaks sorting ties; nulls
sort last in both directions. Empty groups mean inspect the chosen universe.
Missing required filter values fail that condition, including boolean false;
an OR group can pass through another explicitly satisfied condition. Missing
display-only columns do not exclude a company. Excluded rows remain inspectable.

Technical coverage includes SMA20/50/200 position (false means at/below; use a
negative distance filter for strictly below), alignment, RSI/stochastic, MACD,
ADX, relative volume, 52-week distances, ROC, contraction, breakout/breakdown and
eight confirmed chart-pattern flags. Pattern/event flags look back five closed
sessions; a false flag requires sufficient contiguous history (30 for patterns,
25 for breakout rules), otherwise null. "Confirmed" refers to geometry and close
rules only. Fundamental filters cover size, valuation, growth, profitability and
financial health; risk filters retain full common windows and price-return,
zero-risk-free Sharpe conventions. `/screening/metrics` is the executable catalog.

Requests use read-only PostgreSQL transactions with local 2-second statement
timeouts, a cooperative 20-second computation deadline, and two concurrent screen
slots per process. Batch history has a shared 30-second deadline and up to eight
distinct cutoffs (maximum 160 company evaluations). Capacity returns 429; deadlines
return 503; invalid scope returns 422. No partial page is returned on failure.
Existing public-demo middleware/rate restrictions still apply to all endpoints.
No refresh, indexing, schema DDL or model initialization occurs here.

## Historical behavior and limits

History input is `{"screen": <request>, "cutoffs": [<aware ISO UTC dates>]}`.
It returns descriptive memberships and observations, not backtest returns or
threshold optimization. Financial observations require `available_at <= cutoff`
and period end within cutoff; existing restatement/version selection applies.
Current-only valuation metrics stay unavailable at every explicit cutoff. Prices
are truncated before indicators/pivots/patterns; final candles closing after an
intraday cutoff are excluded using the actual exchange schedule, including DST
and early closes. Future pivot confirmations cannot enter evidence. A pattern may
later invalidate; inspect its status at each requested cutoff independently.

Prices are current revised storage, not a vintage dataset. Provider back-adjustment
and later revisions may exist in retrospective results. Unknown/provisional fetch
provenance stays unknown/provisional; elapsed calendar close alone cannot establish
that a persisted candle was final. Missing sessions never get forward-filled.
The explicitly fictional daily fixture has a finite June 2026 horizon and stays
stale thereafter. Risk output names its fictional benchmark instead of SPY/QQQ.
Current screens can display the latest stored closed endpoint with a stale warning,
matching current stored-report behavior. Explicit historical cutoffs instead retain
the requested end-session alignment: trailing gaps make affected metrics unavailable,
rather than silently substituting an earlier session. Inspect dates before comparing.

## Dashboard and research

Stock Screener has grouped metric controls, visible editable educational presets,
explicit AND/OR rows or advanced groups, cutoff/period/currency/windows, selectable
columns, stable sort/page controls, exclusions, explanations and raw provenance.
Presets cover growth, profitability, value, health, momentum, oversold, breakouts,
cash flow, contraction, low volatility and combined fundamental/technical
observations. Thresholds are examples, not empirically validated strategies.

Technical/Fundamental buttons transfer the company and cutoff and load that
workspace. Valuation transfers selection without manufacturing assumptions.
Comparison adds an explicit selection (up to four); research prepares an editable
question with observed conditions and selected domains. Submission remains in the
existing terminal. Synthetic research requires DEMO alone and explicit
`technical_demo:true`; source evidence remains labeled fictional.

`POST /ask` accepts a typed `screening` request. It runs deterministically with
`screening_context` and no LLM. The three exact supported natural examples are:
"Which monitored companies have positive revenue growth and operating margins
above 15%?", "Which monitored stocks are above their 200-day moving average?",
and "Find monitored companies with RSI below 30." (explicit numeric RSI threshold
may vary). Other screening questions ask for explicit request-owned filters.
Terms such as "relatively low P/E" do not create an implicit threshold. Typed
screen and outer cutoff must agree. For deeper research run the screen, then
select explicit companies in the existing four-agent workflow; a ResearchRequest
cannot silently execute or ignore embedded screen filters.

## Offline verification

Never point tests at a live database or run ingestion for screening requests.

```bash
PYTHON_DOTENV_DISABLED=1 TEST_DATABASE_URL=postgresql+psycopg2://TEST_USER@127.0.0.1:55447/technical_test python -m pytest -q
PYTHON_DOTENV_DISABLED=1 python -m scripts.evaluate_screening --output /tmp/screening-evaluation.json
PYTHON_DOTENV_DISABLED=1 python -m scripts.evaluate_screening --output /tmp/screening-evaluation-repeat.json
cmp /tmp/screening-evaluation.json /tmp/screening-evaluation-repeat.json
NODE_PATH=/tmp/market-technical-browser/node_modules TEST_DATABASE_URL=postgresql+psycopg2://TEST_USER@127.0.0.1:55447/technical_test python -m scripts.check_application_browsers --harness screening --harness technical
```

The isolated browser helper creates a random application schema, seeds only
bundled offline fixtures, starts/stops its own API and drops only its created
schema. `--public-demo --harness screening` checks the actual public restrictions
and zero external browser requests. The descriptive evaluator builds an in-memory
fictional database and uses fixed cutoffs; its separate output never replaces
committed backtest/relevance artifacts. No profitability claim follows.

To open a separately seeded offline review application in WSL (only after the
disposable PG17 cluster is available on 127.0.0.1:55447; choose a new database name
if the example already exists):

```bash
export PATH="/tmp/market-technical-venv/bin:/tmp/market-technical-pg17/bin:$PATH"
export PYTHON_DOTENV_DISABLED=1 DATA_MODE=demo DEPLOYMENT_MODE=public_demo
export RESEARCH_LLM_ENABLED=false NEWS_ENABLED=false
createdb -h 127.0.0.1 -p 55447 technical_demo_review
export DATABASE_URL=postgresql+psycopg2://nthuang@127.0.0.1:55447/technical_demo_review
python -m backend.migrations
python -m scripts.ingest --mode demo
python -m uvicorn backend.main:app --host 127.0.0.1 --port 18047
```

Open `http://127.0.0.1:18047/dashboard`, choose the fictional DEMO universe, load
Growth and profitability, add RSI between 0 and 100, and inspect conditions/sources.
Try historical cutoffs 2024-01-03T15:00:00Z and 2026-06-30T23:59:00Z. Transfer DEMO
to Technical, inspect confirmed pivots/patterns, then prepare research. Financial
health, valuation and low-volatility presets expose missing inputs and thresholds
without fabricating real-company data. Public-demo rate limits intentionally apply.
These commands are prepared instructions, not a deployment performed in this cycle.

The `/tmp` verification resources are ephemeral; check their existence before use.
The development handoff records exact environment versions, restore commands and
actual test/security results. In particular, current dependency auditing reports
four unresolved orjson 3.13.0 advisories; do not infer a clean audit from older
historical verification notes.

If those temporary destinations are absent, restore in WSL using the existing
Python/uv installation. Keep a WSL terminal open during setup and verification so
the distro does not shut down between commands. The following creates ONLY new
temporary destinations; never run initdb over an existing data directory:

```bash
/home/nthuang/.local/bin/uv venv --python /home/nthuang/.pyenv/versions/3.13.5/bin/python /tmp/market-technical-venv
/home/nthuang/.local/bin/uv pip sync --python /tmp/market-technical-venv/bin/python --require-hashes requirements-bootstrap.lock requirements.lock
bash scripts/build_disposable_pgvector.sh /tmp/market-technical-pg17
export PATH="/tmp/market-technical-venv/bin:/tmp/market-technical-pg17/bin:/home/nthuang/.nvm/versions/node/v20.20.2/bin:$PATH"
export PYTHON_DOTENV_DISABLED=1 DATA_MODE=demo
initdb -D /tmp/market-technical-pg17-data --encoding=UTF8 --auth=trust --no-locale
printf "timezone = 'UTC'\n" >> /tmp/market-technical-pg17-data/postgresql.conf
pg_ctl -D /tmp/market-technical-pg17-data -l /tmp/market-technical-pg17.log -o '-h 127.0.0.1 -p 55447 -k /tmp' start
createdb -h 127.0.0.1 -p 55447 technical_test
export TEST_DATABASE_URL=postgresql+psycopg2://nthuang@127.0.0.1:55447/technical_test
python -m pytest -q
npm install --prefix /tmp/market-technical-browser playwright@1.65.1
node /tmp/market-technical-browser/node_modules/playwright/cli.js install chromium
NODE_PATH=/tmp/market-technical-browser/node_modules python -m scripts.check_application_browsers --harness screening --harness technical
```

Optional existing embedding regression profile (public pinned model asset download,
no SEC/Yahoo/Groq/Tavily calls):

```bash
/home/nthuang/.local/bin/uv pip install --python /tmp/market-technical-venv/bin/python --require-hashes -r requirements-embeddings.lock
python -m scripts.setup_filing_model --directory /tmp/market-technical-bge --download
HF_HUB_OFFLINE=1 python -m scripts.check_filing_embeddings --directory /tmp/market-technical-bge --output /tmp/embedding-check.json
python -m scripts.evaluate_filings_v2 --model-directory /tmp/market-technical-bge --output /tmp/retrieval-check.json --check
```

The last command currently exits 1 at the preserved relevance release gate; that
is expected while independent review/acceptance remains incomplete. Inspect its
actual security/integrity diagnostics separately from the relevance release result.
