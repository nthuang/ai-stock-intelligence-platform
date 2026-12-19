# Fictional public demo acceptance — December 11, 2026

Public deployment now uses `backend/public_demo.py`, never the historical market
CSVs. Three fictional equities (DEMO, DEMOL and EDUCO) and two fictional benchmarks
(DEMO_BENCH, EDU_BENCH) have 625 exchange-session observations each from January
2024 through June 2026. Analytic trend/oscillation/volume functions generate new
OHLCV; observations are not renamed real prices. DEMO reuses the existing synthetic
technical series. Values remain descriptive educational fixtures, not forecasts.

Financial statements for three companies derive from the existing explicitly
synthetic financial fixture with consistent scaled values and distinct identities.
Existing DEMO filing, news, sentiment and portfolio examples remain fictional.
Other companies have no invented filing/news history: missing evidence stays
unavailable. Public portfolio benchmark closes now match the public market
benchmark exactly; the original nonpublic portfolio regression fixture is preserved.

## Isolation and initialization

The public ingest branch executes before historical seed/CSV paths. It requires
offline mode and refuses a nonempty application database unless its fictional
marker already exists. Repeat seed verifies rather than overwriting history.
Startup requires the marker, exact equity/benchmark membership, synthetic financial
identities, no private portfolio rows, and matching generated OHLCV values/dates.
An old historical-demo/private volume therefore fails closed and is not sanitized.
Use a NEW dedicated project/database; never reset an existing volume to get past
the check. This marker is an accidental-misconfiguration guard, not multi-tenant
security or protection from an administrator rewriting database contents.

Public prices, selection defaults, benchmark labels and research examples are
fictional. Existing SPY/QQQ request enum values remain compatibility aliases in
public analytics only; returned benchmark identities/prices are fictional. Private
analytics keep actual SPY/QQQ semantics. Private portfolio keys, LLM opt-in and
provider keys are explicitly empty/disabled in the demo override. No model setup,
source scraping or schema changes occur at API startup.

Immutable regression inputs `stocks_processed.csv`, `benchmarks_demo.csv` and
`backtest_metrics.json` are unchanged and remain available to the existing local
historical regression harnesses. They are not read by public ingestion. The image
still includes them for regression smoke compatibility; that does not select them
as public application data.

## December 18 terminal verification

The [redesigned dashboard](dashboard.md) uses the same public guard and rate
limits. Local verification used a separate Docker project, `ui-verify-20261218`.
Build, health, public smoke, the fictional browser workflow, the private browser
suite and separate durable replay passed locally. The public workflow checks
for 429 responses and external page requests. Research reported zero model
attempt reservations and zero news requests. Hosted CI on the changes is pending.

Follow [the named demo instructions](deployment.md#rebuild-the-existing-fictional-demo)
to rebuild `market-fictional-20261211` independently. Allow a full rate window
after HTTP smoke. With Linux-local Node and Playwright installed, these are the
workflow checks. The last two require a separately provisioned, explicitly
disposable TEST_DATABASE_URL. Never set that variable to a demo or private volume.

```bash
python -m scripts.smoke_test --base-url http://localhost:18002
sleep 65
NODE_PATH=/tmp/market-browser/node_modules TEST_BASE_URL=http://localhost:18002 node scripts/check_public_dashboard.cjs
NODE_PATH=/tmp/market-browser/node_modules python -m scripts.check_application_browsers
NODE_PATH=/tmp/market-browser/node_modules python -m scripts.check_research_resume
```

CI writes masked screenshots and a JSON summary of the harness, source line,
route, console error categories and recent HTTP statuses to `browser-failures`
on failure. Keyless localhost public checks can also retain a Playwright trace.
Private harnesses deliberately omit traces because they can capture headers.
Artifacts expire in five days. Local runs can set BROWSER_ARTIFACTS to a new
temporary directory to enable capture.

## December 11 verification

- Targeted tests reject pre-existing data and altered/renamed market history and
  verify repeatability, long warm-up coverage, OHLC bounds and benchmark parity.
- All eight existing Chromium harnesses passed on their historical regression
  data. A separate public harness exercises fictional technical/fundamental/risk,
  screening, DCF, filings, sentiment, portfolio and actual Research Terminal SSE;
  it passed against both native and Docker APIs with zero external requests.
- Fixed duplicate DEMO selections exposed by the richer watchlist and a confirmed
  mobile benchmark-selector overflow. No financial assertions were weakened.
- Docker Desktop 4.44.3 / Engine 28.3.2 is now available. New projects only:
  `market-fictional-20261211` and `market-vector-20261211`. Explicit migration,
  ingestion, API health, HTTP smoke, public browser, restart and post-restart smoke
  passed. Checkpoint revision 2 setup passed inside the disposable API container.
- Pinned PostgreSQL 17.10/pgvector 0.8.2 Docker infrastructure passed full
  fresh/upgrade/repeat/custom-dump-restore and preserved corpus/vector identities.
  This is synthetic rehearsal, not restoration of the user's private backup.
- Optional inference image built with the locked CPU profile. Twenty-six focused
  tests passed with `--network none`; existing pinned assets were then explicitly
  copied into a separate network-disabled container. Real BGE and sentiment hash,
  inference/label/truncation acceptance passed. No model download occurred there.
- Original backtest reproduced unchanged, news policy 60/60 + 16/16 passed,
  frozen retrieval integrity passed with human release acceptance still false,
  and all-profile dependency re-audit found zero known vulnerabilities.

Final full-suite count/time and outstanding gates are in the latest handoff.
Current desktop/mobile screenshots were generated after the public harness passed
and visually inspected. Independent relevance review and live-provider factual
acceptance remain separate from fictional content acceptance.

## Startup and verification commands

From the repository, after inspecting the merged configuration:

```bash
docker compose -p NEW-fictional-demo --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml config --quiet
docker compose -p NEW-fictional-demo --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml up --build -d --wait api
python -m scripts.smoke_test --base-url http://127.0.0.1:18002
NODE_PATH=/tmp/market-sentiment-browser/node_modules TEST_BASE_URL=http://127.0.0.1:18002 node scripts/check_public_dashboard.cjs
```

The public browser harness respects the existing rate limit with a window between
phases. Don't run smoke/browser workloads simultaneously against one public quota.
Native legacy harnesses remain separate and preserve all their original assertions:

```bash
PYTHON_DOTENV_DISABLED=1 python -m pytest -q
NODE_PATH=/tmp/market-sentiment-browser/node_modules python -m scripts.check_application_browsers
NODE_PATH=/tmp/market-sentiment-browser/node_modules python -m scripts.check_application_browsers --public-demo --harness public
NODE_PATH=/tmp/market-sentiment-browser/node_modules python -m scripts.check_research_resume
```

Set TEST_DATABASE_URL explicitly to the owned disposable cluster as documented in
the handoff. Never select a live database. Stop only task-owned projects with
`docker compose ... stop`; no `down -v` or volume deletion is needed.

## Measured Docker observations

`data/processed/fictional_docker_measurements.json` records actual observations:
final base/public image 160,425,351 bytes; optional CPU image 201,641,395 bytes. Initial
cached rebuild + dependency initialization + wait-to-healthy took 37.60s; this is
not a cold uncached build time. Idle API 141.1 MiB / .20% CPU and PostgreSQL 70.32
MiB / .00% CPU were single snapshots, not peak/load measurements. Thirty published
loopback HTTP health requests: median 10.71ms, nearest-rank p95 25.21ms, zero
errors. Client: Windows PowerShell Invoke-RestMethod. Native PostgreSQL API and
retrieval measurements have separate scopes/artifacts in performance-benchmarks.md.

No hosting, paid provisioning, commit, push, real provider request, real email or
private database migration was performed. Existing stock-review/n8n data and
volumes were not used or deleted.
The task-owned verification projects, model container and native test cluster were
stopped after verification. Their files/volumes were preserved; no existing service
was stopped. Restart the owned cluster before using its prepared pilot database;
native /tmp resources are ephemeral and may need recreation after WSL shutdown.

Suggested reviewed commit sequence (commands prepared, not executed):

```bash
# 1. Public data correction and preserved regression coverage
git add backend/public_demo.py backend/universe.py backend/main.py backend/quantitative.py backend/schemas.py backend/filings/api.py backend/portfolio_demo.py backend/static/dashboard.html scripts/ingest.py scripts/smoke_test.py scripts/check_application_browsers.py scripts/check_public_dashboard.cjs tests/test_public_demo.py docker-compose.demo.yml .github/workflows/ci.yml
git diff --cached --stat
git commit -m "fix: isolate independently generated fictional public demo data"
# 2. Operational verification tools
git add scripts/approved_pilot.py scripts/benchmark_postgres.py scripts/benchmark_retrieval.py tests/test_pilot_guards.py
git diff --cached --stat
git commit -m "test: prepare bounded provider pilot and PostgreSQL benchmarks"
# 3. Actual evidence and documentation
git add README.MD docs/fictional-public-demo.md docs/release-readiness.md docs/deployment.md docs/operations.md docs/live-provider-validation.md docs/performance-benchmarks.md docs/research-development-handoff.md docs/recruiter-walkthrough.md docs/dashboard-fictional.png docs/technical-mobile-fictional.png data/processed/fictional_*.json
git diff --cached --stat
git commit -m "docs: record fictional demo and Docker acceptance evidence"
# Only after operator review/choice:
git push -u origin HEAD
gh run list --workflow ci.yml --limit 5
gh run view RUN_ID
gh run view RUN_ID --log-failed
```

Hosted CI now retains all eight legacy browser assertions on regression data and
adds separate fictional-only public acceptance against the built container. Human
relevance release gates remain separate; a green CI run is not human approval.
