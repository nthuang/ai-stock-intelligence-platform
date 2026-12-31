# Fundamental analysis: implementation and operations

December 9: the independent [financial document backend](financial-rag.md) adds explicit
SEC HTML ingestion, immutable corpus versions, local embeddings and hybrid retrieval.
December 10 integration exposes these services under Business Research / Financial Filings
and through Fundamental-only scoped LangChain tools. Exact filing quotations remain
attributed evidence, with no unrestricted model narrative or automatic numerical forecasts.
The research question/cutoff can transfer into the terminal; the existing valuation button
attaches explicit assumptions while retaining selected filing context. Statements, ratios
and valuation formulas are unchanged. Corpus/extension setup remains explicit and separately
scoped; no live DB has been migrated. Independent relevance review is still pending.

## Scope and architecture

Reported financial facts are separate from the minute-by-minute price pipeline. `financial_data.py` normalizes SEC data and resolves reporting periods; `financial_ingestion.py` controls explicit refreshes; `fundamentals.py` contains typed deterministic calculations and read services. `financial_demo.py` provides only fictional educational statements. No LLM calls, agent orchestration, portfolio tracking, predictions, screening, or trading were added.

Read APIs never contact providers. The dashboard reuses the existing JavaScript/SVG architecture. Annual, quarterly, and TTM selections are available, with normalized statement explorers, history charts, metric definitions, source observations, and filing links. These are selected standardized line items, **not complete audited statements or footnotes**.

SEC Company Facts and Submissions are the primary reported-data sources. Optional Yahoo metadata provides a current equity quote/profile/share snapshot, not historical accounting information. Official references: [SEC API documentation](https://www.sec.gov/search-filings/edgar-application-programming-interfaces), [automated access requirements](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data), and [SEC developer FAQ](https://www.sec.gov/about/webmaster-frequently-asked-questions). SEC accepts no API key for these public read APIs; a declared request identity is required. The application uses substantially less than the SEC's published ten-request-per-second ceiling.

## Schema and migrations

A small forward-only migration runner replaces production `create_all` initialization. It uses frozen SQLAlchemy revision definitions rather than evolving runtime models. This avoids another dependency for the current two additive revisions; future alterations must be explicit new revisions, never edits to a previously deployed revision. This is not a general Alembic replacement.

- Revision 1 is the exact prior technical-analysis schema: prices, observation timestamps, watchlist, news/research caches, usage counters, alert deliveries, and price-history state.
- Revision 2 adds `financial_companies`, `financial_filings`, `financial_observations`, `financial_provider_cache`, `financial_refresh`, and `financial_provider_budget`.
- `schema_revisions` records applied versions in the same transaction as DDL.
- PostgreSQL advisory transaction locking serializes migrations, with a ten-second lock timeout. Failed migrations roll back. No destructive downgrade exists.
- An empty database is initialized. An unversioned database is adopted **only** if its tables, columns, type attributes, nullability, keys, indexes, and constraints match the frozen baseline. Unknown, partial, or incompatible schemas are refused before stamping.
- Runtime startup verifies current revision and schema compatibility without migrating. Ingestion also requires the current schema. Migration and seeding are separate operations.
- Compose orders PostgreSQL health → migration completion → ingestion completion → API. Optional n8n still depends on API health; its ports, volume, credentials, and profile are unchanged.

The verifier accounts for PostgreSQL FLOAT's double-precision representation and SQLite's lack of timezone type metadata. PostgreSQL is the production migration target; transactional guarantees are tested there. SQLite is only a unit-test convenience.

Normalized observations use `NUMERIC(32,8)`; values outside its range or precision are rejected instead of silently rounded. The content-derived primary key includes issuer, taxonomy, tag, unit, start/end, accession, and value. Identical duplicate facts are idempotent; distinct reported versions are retained. Indexes support ticker/concept/end/availability queries. Filing identities are unique by ticker/accession. Each company batch (company, filings, observations, successful-refresh state) commits atomically. Caches and attempted-request budgets commit independently, so failed attempts still consume budget. Prior financial observations are never deleted on provider failure.

## Safe backup and local upgrade

These commands are for the owner to run after approving the live upgrade. Development verification does not authorize migration of `stock-review`. Do not use `down -v`, drop tables, or stamp an unknown schema.

First ensure you have the intended source revision and preserve the previously working image/revision. Pause scheduled workflows during maintenance so they do not attempt requests during API downtime. Do not publish or share database backups.

```bash
mkdir -p backups
chmod 700 backups
# Stop the API price writer while taking the final pre-upgrade backup.
docker compose -p stock-review stop api
# Match these database/user names to the existing Compose installation.
docker compose -p stock-review exec -T postgres pg_dump \
  -U stock_user -d stock_db --format=custom > backups/stock-review-before-fundamentals.dump
chmod 600 backups/stock-review-before-fundamentals.dump
# A successful exit and a readable catalog are necessary, not proof of recoverability.
docker compose -p stock-review exec -T postgres pg_restore --list \
  < backups/stock-review-before-fundamentals.dump > backups/stock-review-backup-catalog.txt
```

Before a valuable live upgrade, restore that backup into a **separate disposable PostgreSQL database** with `pg_restore --no-owner --no-acl -d DISPOSABLE_DATABASE ...` and test migration there. Do not restore over the live database as a routine rollback procedure. Record the previous image ID (for example `docker compose -p stock-review images api`) and preserve it with `docker image tag IMAGE_ID stock-review-api:before-fundamentals` before rebuilding.

After a verified backup and approved maintenance window:

```bash
docker compose -p stock-review build api ingest migrate
# Explicit upgrade; no dependencies started and no seed or provider requests.
docker compose -p stock-review run --rm --no-deps migrate
# Existing records are sufficient; startup verifies the new schema.
docker compose -p stock-review up -d --no-deps --wait api
```

`python -m backend.init_db` remains a compatibility alias for migration **only**, with no seeding. On fresh installations, normal `docker compose ... up --build -d --wait api` runs the full dependency chain. Direct Python operation requires `python -m backend.migrations` before `python -m scripts.ingest` and Uvicorn.

If migration refuses a schema, preserve its error and inspect the schema; do not bypass checks or stamp it manually. A PostgreSQL migration failure rolls back its transaction, allowing the previous application to restart against unchanged tables. After a successful additive migration, prior price/news tables are retained; rollback application code using a preserved image with `--no-deps`, or restore a verified backup into a separate database and explicitly switch the application to it. Never automatically delete the upgraded database or volumes.

## Configuration and daily refresh

No private `.env` is edited by this implementation. Add these settings yourself when live SEC ingestion is wanted:

```dotenv
SEC_USER_AGENT=YOUR_APPLICATION_NAME YOUR_REAL_CONTACT_EMAIL
FUNDAMENTALS_TTL_HOURS=24
SEC_DAILY_REQUEST_LIMIT=60
```

The first line is a template, not a usable identity. Use an actual contact address you control. No real SEC validation request is made without an approved identity and bounded request scope.

Run an explicit refresh after migration, or for a newly added monitored company:

```bash
docker compose -p stock-review run --rm --no-deps api \
  python -m scripts.refresh_fundamentals --ticker AAPL
# All current watchlist equities; optional current Yahoo quote/profile:
docker compose -p stock-review run --rm --no-deps api \
  python -m scripts.refresh_fundamentals --with-yahoo
```

Without `--with-yahoo`, price-based valuations remain unavailable unless a fresh current snapshot is already cached. The CLI iterates the current active watchlist every run, so new companies are picked up without code changes; the single-company form provides on-demand admission refresh. SPY and QQQ are not treated as operating companies.

Use the existing host's scheduler for a reliable daily job; there is no new always-running service. For example, put the following in a private executable shell script, replacing the path with the actual repository directory:

```bash
#!/usr/bin/env bash
set -euo pipefail
cd '/mnt/c/users/Nathan Huang/ai-stock-intelligence-platform'
exec docker compose -p stock-review run --rm --no-deps api \
  python -m scripts.refresh_fundamentals --with-yahoo
```

Schedule that script once daily in cron/systemd or an explicitly configured existing n8n schedule. A cron example is `15 7 * * * flock -n /tmp/market-fundamentals.lock /ABSOLUTE/PATH/refresh-financials.sh >> /PRIVATE/LOG/PATH/fundamentals.log 2>&1`. This uses the scheduler host's timezone. No schedule is installed automatically. The persistent TTL and advisory locks also prevent duplicate refreshes across processes. Monitor the CLI exit status/JSON and the API `refresh.status`, `last_success`, `last_attempt`, and `next_attempt` fields. Provider errors retain the last successful data and appear as stale, not fresh.

SEC HTTP requests have a ten-second timeout, a 30 MB decompressed-body limit, persistent per-UTC-day budgets, and at least 0.55 seconds between attempts. Transient server/network failures get at most three attempts with 1/2-second backoff. HTTP 403/429 stops retries and sets a global ten-minute cooldown; a failed company refresh has a fifteen-minute retry delay. A shared advisory lock serializes financial SEC requests across application workers. The default TTL is 24 hours, clamped to 1–168 hours; the SEC budget is clamped to 1–500 requests/day. Yahoo snapshots cache for 24 hours and have a separate 20-attempt daily budget, using yfinance's built-in networking behavior. The optional Yahoo library call does not inherit SEC's explicit ten-second HTTP timeout.

Offline mode and `public_demo` refuse financial provider refreshes before contacting SEC or Yahoo, regardless of configured credentials. The demo override clears SEC identity and AI/news credentials.

## Accounting concepts and periods

`CONCEPTS` in `financial_data.py` is the authoritative mapping. Revenue prioritizes `RevenueFromContractWithCustomerExcludingAssessedTax`, then `Revenues`, then `SalesRevenueNet`; the selected tag is retained and not silently discarded. Revenue tax treatment can differ across issuers, so cross-company comparisons still require filing review. No industry-specific banking revenue mapping is inferred.

Total liabilities use the direct instant `Liabilities` observation only. Debt is a separate metric. Other principal tags are `GrossProfit`, `OperatingIncomeLoss`, `NetIncomeLoss`, `EarningsPerShareDiluted`, `NetCashProvidedByUsedInOperatingActivities`, `PaymentsToAcquirePropertyPlantAndEquipment`, `CashAndCashEquivalentsAtCarryingValue`, `Assets`, `StockholdersEquity`, `AssetsCurrent`, `LiabilitiesCurrent`, `DebtCurrent`, `LongTermDebtNoncurrent`, and common shares outstanding (`CommonStockSharesOutstanding`, with `dei:EntityCommonStockSharesOutstanding` as the alternate). Restricted cash, total liabilities, equity including noncontrolling interests, lease-only debt, and non-equivalent expense tags are not interchangeable substitutes.

Only 10-K/10-Q and amendments with recognized standard tags are supported. IFRS-only foreign issuers, custom tags, dimensions/segments, and full financial statement presentation are outside this increment. A CIK mapping alone does not guarantee metric coverage. Reporting `fy`/`fp` are retained as **filing context**, not assumed to identify every comparative fact's economic period.

- Instant: no start date (balance-sheet or share observation).
- Standalone quarter: 70–105 days, supporting ordinary 13/14-week quarters.
- Annual: 350–380 days, supporting 52/53-week fiscal years.
- YTD: 150–300 days. Other durations are retained but not forced into quarters.
- Quarterly subtraction requires same tag, unit, fiscal start, and filing accession, with a valid one-quarter gap between cumulative ends. Direct quarterly reports take precedence. EPS is never subtracted.
- TTM uses a reported full-year flow at its year-end or four contiguous, nonoverlapping standalone quarters of the same tag/unit. Missing quarters are not bridged. TTM EPS is not synthesized from changing share denominators.

**Coverage tradeoff:** typical Company Facts cash flow entries put Q1, six-month, nine-month, and annual cumulative amounts in different accession numbers. Same-filing reconciliation is often unavailable, so standalone Q2/Q3/Q4 cash flow and non-year-end TTM cash flow may remain null even when each cumulative total exists. The realistic synthetic fixture tests this deliberately. Loosening the requirement would assume the earlier cumulative amount was unchanged; that is not proven by these inputs. A future filing-level reconciliation layer is the appropriate extension. Annual cash flow and properly compatible same-filing quarterly flows are supported now.

## Availability, amendments, and provenance

Each source observation retains CIK/company identity linkage, provider, taxonomy/tag, unit, period start/end, filing context, accession, form, filed date, acceptance/availability timestamps, retrieval time, and filing URL. Direct and derived metrics reference stored observation IDs; input-period metadata exposes which periods and units were actually combined. Derived statements identify their input observations. Conflicting same-filing values are withheld rather than arbitrarily chosen.

At an explicit cutoff, only facts whose availability time and period end are at/before the cutoff participate. The most recent eligible filing version wins for each accounting tag/period/unit before mapped alternatives are resolved. Later amendments/restatements cannot enter earlier cutoffs. When exact acceptance is absent (including older filings outside Submissions' recent window), availability is conservatively next midnight in New York after the filed date. Explicit timestamp offsets are honored; offsetless acceptance timestamps are interpreted in New York time.

Acceptance is an availability proxy, not a complete dissemination log; SEC does not guarantee it is the exact public publication time. Old Submissions archive files are not fetched automatically; Company Facts still preserves older accession/filed provenance. This trades precision for a bounded request count. Current company identity/SIC information is not a historical profile. The history endpoint displays periods as known **by the selected common cutoff**, including restatements then known; it is not a rolling series of individually contemporaneous snapshots.

Stored price history is reconstructed and is not vintage data. Current Yahoo snapshots are never admitted to explicit historical queries. Historical valuation charts therefore remain unavailable. This avoids presenting today's shares/profile as historical facts.

## Metric conventions

All amounts require compatible currency, period, and positive denominators where specified. No missing input becomes zero. The API includes the exact formula for each metric; monetary units are original currency units, not millions. Negative earnings make ordinary P/E unavailable. Negative FCF can produce a negative FCF yield, but not an ordinary positive-denominator price/FCF multiple.

| Metric | Application definition |
|---|---|
| Market capitalization | Current Yahoo price × current Yahoo shares from one retrieved equity snapshot; price must be dated within seven days, statement end within 550 days, currency must match |
| Enterprise value | Simplified EV = capitalization + current/noncurrent debt − period-end cash; excludes preferred equity and noncontrolling interests |
| Trailing P/E, price/sales, price/book | Current capitalization / positive TTM net income, TTM revenue, or period-end stockholders equity |
| EV/EBITDA | Simplified EV / positive (TTM operating income + TTM depreciation/depletion/amortization); an operating EBITDA proxy, not adjusted EBITDA |
| Price/FCF, FCF yield | Capitalization / positive TTM FCF; 100 × TTM FCF / capitalization |
| Revenue, profits, diluted EPS | Direct compatible reported concepts; EPS is not inferred from net income and a mismatched share count |
| Gross, operating, net margins | 100 × corresponding profit / positive same-period revenue |
| FCF | Operating cash flow − nonnegative cash payments for property, plant and equipment; acquisitions excluded |
| ROE / ROA | 100 × period net income / positive average of balances at period start−1 day and end; quarterly values are not annualized |
| Debt, net debt | DebtCurrent + LongTermDebtNoncurrent; subtract cash for net debt; both debt inputs required |
| Debt/equity, current ratio | Debt / positive equity; nonnegative current assets / positive current liabilities |
| Interest coverage | Operating income / positive same-period interest expense |
| Revenue, income, EPS, FCF YoY growth | 100 × (current / positive comparable prior-year value − 1); nonpositive base is undefined |
| Revenue CAGR | Positive contiguous annual revenues, same tag, at most five fiscal-year intervals; (latest/earliest)^(1/intervals)−1, ×100 |
| Common share-count change | Unadjusted year-over-year share-count change, **not a dilution estimate**. Splits and issuance are not separated |
| ROIC, forward P/E, PEG, dividend yield | Explicitly unavailable pending reliable operating-tax/invested-capital conventions or appropriately dated estimates/dividends |

Price-based valuations always use TTM flows regardless of the statement selector. Their current market snapshot is separately identified; it is not a provider-supplied ratio. Financial institutions (current SIC 6000–6999) receive not-applicable statuses for industrial-company EV, EV/EBITDA, debt/equity, current ratio, and interest coverage. Other industries still need careful interpretation. Missing debt components or depreciation can make many metrics legitimately unavailable.

## APIs and dashboard checks

```text
GET /fundamentals/AAPL?period=ttm&currency=USD&limit=12
GET /fundamentals/MSFT/history?period=annual&limit=5
GET /financial-statements/NVDA?period=quarterly
GET /fundamentals/AAPL?period=annual&cutoff=2025-05-01T20:00:00Z
GET /fundamentals/DEMO?period=annual
```

Tickers must be monitored equities or the benchmark ETFs (which return not-applicable). The fictional DEMO symbol is allowed only in offline mode. Period is annual/quarterly/ttm; currency is a three-letter uppercase unit, with no FX conversion. History is bounded to 1–40 periods; observation loading is capped at 100,000 with an explicit unavailable response on overflow. Aware cutoffs cannot be future-dated. Missing financial data, stale retrieval, failed refreshes, and unsupported benchmark ratios have explicit status/reason fields. No endpoint fetches external data.

Start a separate offline demo, preserving all live volumes:

```bash
docker compose -p portfolio-demo --env-file .env.example \
  -f docker-compose.yml -f docker-compose.demo.yml up --build -d --wait api
```

Visit `http://localhost:18002/dashboard`. The Fundamental Analysis workspace initially selects **DEMO Learning Company — SYNTHETIC**. Try annual, quarterly, and TTM periods; switch the income/balance/cash-flow explorer; expand definitions and educational text; choose a historical cutoff; and inspect provenance. Selecting actual AAPL/MSFT/etc. in the offline demo returns unavailable financial data instead of fabricated accounts. Synthetic sources never link to purported SEC filings. The original market-price and backtest fixtures remain unchanged.

The optional Playwright harnesses are `scripts/check_technical_dashboard.cjs` and `scripts/check_fundamental_dashboard.cjs`. They use `TEST_BASE_URL` and a Node-resolvable Playwright installation. Separate public-demo test runs by a minute to respect the existing 30-request/client/minute policy; do not disable that restriction to make tests pass.

## Completion verification — November 30, 2026

Confirmed interrupted-implementation problems and fixes:

- Malformed/duplicated API migration and ingestion definitions prevented Compose YAML parsing. The intended ordered startup dependencies are restored.
- Migration comparison rejected PostgreSQL's normal FLOAT/double-precision reflection and SQLite timezone-less metadata. These equivalent representations now compare correctly while schema drift still fails closed.
- API startup did not verify the migration ledger/schema. It now refuses outdated and incompatible schemas without performing migrations.
- The initial EPS test fixture accidentally created contradictory same-filing facts. It now tests a single coherent EPS series, without relaxing conflict rejection.
- Unadjusted share-count change was named dilution. It is now `share_count_change_yoy`, explicitly excluding a dilution interpretation without split reconciliation.
- Decimal normalization could round high-precision values under the default context. Normalization now preserves all supported `NUMERIC(32,8)` digits; higher-scale values are rejected.
- The daily refresh CLI printed failures but exited successfully. It now returns a nonzero exit status for provider/configuration/budget/busy failures, enabling scheduler monitoring.
- Read-only financial APIs, status/provenance, migration preservation, realistic separate-filing cash-flow limitations, and browser behavior now have focused verification.

Final results:

| Check | Actual result |
|---|---|
| Full pytest suite | **214 passed, 0 failed, 0 skipped**, 74.20 seconds; two upstream Starlette/AnyIO test-client deprecation warnings |
| PostgreSQL | Isolated PostgreSQL 14 schemas: exact baseline upgrade, fresh initialization, repeated execution, preserved old rows, incompatible-schema refusal, rollback, concurrent migrations and ingestion; runtime models agree with frozen revisions |
| Existing records | Stock prices, watchlist, news/research caches, usage counters, notification delivery/lease records, observation timestamps and price-history state compared before/after upgrade |
| Financial correctness | Fiscal periods, cumulative subtraction, TTM continuity, amendments/cutoffs, unit separation, ratios, negative denominators, current-vs-historical valuation, precision, budgets, provider failures, persistent caches and offline behavior |
| Backtest | Output byte-identical to committed JSON: −0.6962% net, −0.2165 Sharpe, 123 sessions, 85 trades; original fixture and metrics unchanged |
| News policy | 60/60 retrieval cases, 16/16 guardrail expectations; zero unsupported probes accepted |
| Compose | Ordinary/automation configuration and actual public-demo override both validate |
| Docker | Built API/ingest/migration images; isolated `fundamental-check` project on port 18049 reached healthy state through PostgreSQL 17 → migration → ingestion → API; final extended HTTP smoke checks passed |
| Browser | Chromium technical and fundamental harnesses passed. Financial checks include selection, period/cutoff controls, chart/cards, statements, education, synthetic labels, missing/error states, allowed SEC links and rejected unsafe links, keyboard access, and mobile width |
| Dependency check | `pip check`: no broken requirements. `pip-audit`: 61 installed local Python packages checked, 0 skipped, no known vulnerabilities. This does not audit OS packages or prove absence of vulnerabilities |
| Syntax/whitespace | Python compilation, Node syntax checking, and `git diff --check` passed |

CI now exercises the actual public-demo Compose override, extended HTTP smoke tests, and both browser harnesses with rate-window separation. The workflow was edited locally; no hosted CI run, push, or deployment is claimed.

No live stock-review database, private `.env`, Gmail credentials, original backtest fixture, or existing Docker volume was changed. No live issuer SEC/Yahoo request, email, agent orchestration, commit, or push was performed by this implementation work. Temporary verification containers were stopped after checks; their volumes were retained. The existing portfolio-demo services were left untouched.

Files changed during completion (including changes already saved in the user's intervening `fix` commit): `.github/workflows/ci.yml`, `docker-compose.yml`, `backend/migrations/__init__.py`, `backend/main.py`, `backend/financial_data.py`, `backend/financial_demo.py`, `backend/financial_ingestion.py`, `backend/fundamentals.py`, `backend/static/dashboard.html`, `scripts/refresh_fundamentals.py`, `scripts/smoke_test.py`, `scripts/check_fundamental_dashboard.cjs`, `tests/conftest.py`, `tests/test_api.py`, `tests/test_database_integration.py`, `tests/test_fundamentals.py`, `tests/fixtures/financial_sec_realistic.json`, `README.MD`, `docs/technical-analysis.md`, and this document.

Recommended next phase: filing-level reconciliation for standalone quarterly cash flow and broader concept coverage, followed by bounded deterministic financial/technical question routing. Keep future AI interpretation downstream of these audited services; do not build multi-agent orchestration before strengthening actual issuer coverage.

Suggested commit message: `fix: complete fundamental analysis and verify safe migrations`

## December 8 dashboard integration (verification pending)

Fundamental Analysis now includes an expandable valuation workspace with explicit DCF
inputs, stored candidate/source inspection, cash-flow bars and result tables. Advanced
scenario, sensitivity, reverse DCF, multiple, dividend and margin calculations use editable
JSON requests and the existing provider-free endpoints. Comparison tables reuse `/compare`
and retain complete response provenance. These interfaces still need browser verification
and usability refinement; comparison charts are pending.

The Research Terminal can receive the current explicit DCF assumptions using the workspace
transfer button. The existing Fundamental `valuation_inputs` and `valuation_dcf` tools
remain scoped; no fifth agent or new provider call was introduced. Other valuation methods
remain direct API calculations, not additional agent tools. All UI inputs are hypothetical.

Dedicated advanced financial controls now replace the required JSON workflow; JSON remains optional for developers. The focused valuation suite passed 32 tests outside the sandbox (64.18 seconds, one upstream warning). Browser verification remains pending.

Final valuation verification: comparison charts and sensitivity heatmap are implemented; valuation Chromium checks passed, including explicit DCF transfer and hypothetical report output. Focused valuation plus PostgreSQL recovery: 33 passed. See the development handoff for final regression and diagnostic results.

## December 19, 2026 stored accounting review

Replayed all three cached SEC companyfacts and submissions pairs in memory.
The normalized observations retained all 10,102 original IDs. No SEC refresh,
stored fact mutation or accounting backfill was performed. See the
[snapshot results](research-development-handoff.md#completed-yahoo-snapshot-pilot).

- MSFT annual and quarterly filings and both NVDA quarters explicitly tag
  the line “Interest expense” as InterestExpenseNonoperating. The normalizer
  previously missed this concept. Retain it as a distinct flow and allow
  the same-period positive expense for nonfinancial operating-income
  coverage when InterestExpense is absent. Prefer the original line if
  both exist. Never sum them or use InterestPaid, tax penalties or isolated
  finance-lease interest. The calculated definition and tag identify the basis.
- Cached replay yielded MSFT FY 155.237 / 3.051 = 50.88× and September
  quarter 45.915 / 0.870 = 52.78×. NVDA FY 130.387 / 0.259 = 503.42×
  and October quarter 77.520 / 0.399 = 194.29×. Amounts in USD billions.
  AAPL lacks compatible expense. The [December 29 cached backfill](research-development-handoff.md#cached-interest-backfill-completed)
  persisted the 62 missing observations in the recovery pilot. Stored reports
  and the dashboard now reproduce both MSFT and NVDA ratios. AAPL remains unavailable.
- AAPL year-end CommercialPaper $1.997B and LongTermDebtCurrent $9.906B
  are separately reported components. MSFT reports $9.227B of current
  maturities at June year-end and $4.391B in September. No mapped total
  DebtCurrent is present for either. Keep the total-debt requirement.
  Microsoft depreciation alone cannot substitute for complete D&A.
- NVIDIA's PaymentsToAcquireProductiveAssets explicitly includes
  intangibles in both stored 10-Q cash-flow tables. The July and October
  cumulative totals of $4.434B and $8.856B cannot establish PP&E alone.
  Do not use them for CFO minus PP&E purchases.
- AAPL and NVDA provide cumulative cash flows without the compatible
  same-accession prior span required for their latest standalone quarters.
  MSFT's September standalone quarter gives $58.000B minus $39.367B =
  $18.633B. Do not mix different filings to fill missing quarters.
- Direct income chains lack standalone AAPL September, MSFT June and
  NVDA January fiscal fourth quarters. No compatible same-filing derivation
  filled them. The supported twelve-month periods are the complete fiscal
  years listed in the handoff. The MSFT September and NVDA October
  quarterly earnings are newer. Do not present the three as aligned current
  TTM data. Diluted EPS is a directly reported annual or quarterly amount.
