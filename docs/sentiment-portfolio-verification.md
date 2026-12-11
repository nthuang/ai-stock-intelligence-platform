# Sentiment and portfolio completion record — December 10, 2026

All seven implementation checkpoints are complete. Operational release gates
listed below remain open. No commits, pushes, deployment, live provider requests,
real email, private .env edits, live database migrations or volume deletion were
performed. Existing four agents, LangGraph/LangChain, BGE/pgvector/RAG, technical,
screening, financial/valuation formulas and protected backtest remain in place.

## Checkpoints and retained evidence

1. **Security and news persistence:** three compatible upstream parent upgrades
   remove orjson; new immutable bounded excerpt history uses application revision
   3. Focused migration/cache/news/fundamental/native PostgreSQL group: 76 passed
   in 18.74s. Original audit retained unchanged; new all-profile audit at
   `data/processed/sentiment_dependency_audit.json` reports zero known advisories.
   See [reachability review and sources](dependency-security.md).
2. **Local financial sentiment:** pinned quantized DistilRoBERTa financial ONNX
   model, optional existing CPU profile, explicit setup/jobs, SHA verification,
   original CC0 fictional evaluation and real inference acceptance. Actual 17-case
   accuracy .705882, macro precision .75, recall .768519, F1 .710317. Proposed
   labels remain independently unreviewed. Measured load 1.055s, mean input 5.58ms,
   peak process RSS 202336 KiB; no calibration/profitability claim.
3. **History, News Agent and UI:** strict observation/classification cutoff,
   publication-date distributions, unique coverage clusters, mixed-cluster
   abstention, explicit no coverage, source-linked keyword events, scoped evidence
   and cache versions. Four News tools; dashboard comparisons/counts/trends and
   aligned stored-price context. Focused initial integration: 52 passed in 10.17s.
4. **Private journal/FIFO:** application revision 4, separate constant-time private
   key gate, decimal strings, chronological append-only replay, idempotency,
   preview, fractional FIFO lots, cash/fees/dividends/manual splits. Focused
   portfolio/sentiment/native PostgreSQL group: 56 passed in 20.11s.
5. **Performance, risk, allocation:** actual historical ledger reconstruction,
   contributions separate from gains; supported daily cash-flow-adjusted linked
   returns, bounded conventional-flow XIRR, aligned benchmarks, realized risk,
   company/cash/unknown-sector exposure and explicit user targets. Missing prices,
   unverified invested flow timing and incompatible split history withhold results.
6. **Private APIs/UI/Quantitative tools:** single-owner authorization, no private
   public-demo access, read-only bounded tools and snapshot identity; private SSE
   is ephemeral. External private LLM use requires separate opt-in and defaults
   off. Existing ordinary durable recovery remains. Focused private tool,
   performance and sentiment group: 35 passed in 9.59s.
7. **Offline demo/regression/docs:** separate fictional portfolio database,
   fixture sentiment model identity, eight browser harnesses, native PostgreSQL,
   real models, dependency audit, CI definition and operator documentation.

The final full-suite result and last browser checks are recorded at the top of
the [development handoff](research-development-handoff.md). Earlier progress
counts are intermediate runs, not additional independent cases.

## Actual acceptance observations

- Python 3.13.5; PostgreSQL 17.10; pgvector 0.8.2. Fresh/upgrade/repeat setup,
  checkpoint old-ledger explicit upgrade, complete custom-format dump/restore,
  preserved corpus/hash/identity/embedding snapshot all passed on disposable data.
- All eight isolated Chromium workspaces passed: Technical, Fundamental,
  Valuation/comparison, Research, Financial filings, Screening, Sentiment and
  Portfolio. Public sentiment, screening and portfolio boundaries also passed.
  Harnesses exercised real scoped tools, evidence/SSE, keyboard/mobile layouts
  and zero external requests. Private checkpoint lookup, interruption/resume,
  stable identity and completed replay passed separately in actual Chromium.
- Real BGE: normalized 384-dimensional vectors, semantic ordering and real
  tokenizer chunk boundaries passed. Single-run load 1.370s, 16 documents .168s,
  query .0186s, peak Linux process RSS 409864 KiB (concurrent verification load;
  not a controlled performance benchmark). BGE pins and filing artifacts unchanged.
- Real sentiment acceptance passed all three pinned label cases, finite normalized
  scores, 256-token truncation and blank rejection. Model assets were explicitly
  provisioned, never automatically downloaded by API/tests.
- Frozen filing-v2 retrieval: no company/cutoff/excerpt violations in keyword,
  semantic or hybrid results; empty checks passed, duplicate rate zero. The
  `--check` command intentionally exited 1 with `Release accepted: False` because
  independent human relevance review remains pending. This is not release approval.
- Original backtest output reproduced byte-for-byte in a temporary file. News
  policy: 60/60 retrieval cases, 16/16 guardrails, zero unsupported accepted claims.
  Fictional portfolio artifact reproduced byte-for-byte independently.
- `pip check`, Python compileall, JS syntax, whitespace diff checks and all-profile
  vulnerability scan passed. Windows Node syntax check hit filesystem EPERM;
  the prepared Linux Node runtime successfully completed it instead.
- Four Compose configurations validated (automation, offline demo, RAG, sentiment).
  One current Windows Docker probe with an empty temporary CLI configuration
  found the docker_engine pipe unavailable. No Docker build/runtime smoke test was
  claimed; no repeated daemon troubleshooting. Hosted CI was updated, not run.

## Methodology and supported limits

See [sentiment model/input/history/evaluation/API](financial-sentiment.md) and
[portfolio journal/formulas/privacy/API](portfolio-analytics.md). Daily index is
`(positive-negative)/(positive+neutral+negative)` over unique classified events;
missing coverage is unavailable. Scores are general financial text tone, not
target-company probabilities or return forecasts. Observation/classification
timestamps prevent silently retrospective strict history; revised market closes
are not as-known price vintages.

FIFO includes buy fees in basis and sell fees in net proceeds. Supported daily
return is `Vend/(Vprevious+external_flow)-1`, geometrically linked only where flow
timing conventions are valid; deposits are not gains. XIRR uses bounded 365-day
timestamp discounting and rejects unsupported flow signs/nonconvergence. Risk
uses actual adjusted wealth, sample volatility/252-day annualization/zero risk-free
rate; current-weight covariance estimates are separately hypothetical. Price-only
SPY/QQQ comparisons are not total-return alpha. Corporate actions, tax reporting,
FX and sector metadata are explicitly incomplete. No private durable portfolio
resume or multi-tenant isolation claim; no broker, optimization or trading.

## Safe Linux-local setup and verification

Run from the repository in Linux/WSL. Reuse existing resources if present. The
paths below describe this cycle's disposable environment, not durable storage;
WSL `/tmp` can disappear when the distro stops. Never substitute a live DSN.
The task stopped its owned cluster and keepalive after verification. If the
installation/data already exist, restart only that owned cluster with the
`pg_ctl ... start` command below; skip creation/install commands for existing paths.
If resources are absent, explicitly restore once with the existing builder:

```bash
export PYTHON_DOTENV_DISABLED=1 DATA_MODE=demo
# Only if absent; requires local Python 3.13 and native build prerequisites.
python3.13 -m venv /tmp/market-sentiment-venv
/tmp/market-sentiment-venv/bin/python -m pip install --require-hashes -r requirements-bootstrap.lock
/tmp/market-sentiment-venv/bin/python -m pip install --require-hashes -r requirements.lock
/tmp/market-sentiment-venv/bin/python -m pip install --require-hashes -r requirements-embeddings.lock
bash scripts/build_disposable_pgvector.sh /tmp/market-sentiment-pg17
/tmp/market-sentiment-pg17/bin/initdb -D /tmp/market-sentiment-pg17-data --encoding=UTF8 --auth=trust --no-locale
/tmp/market-sentiment-pg17/bin/pg_ctl -D /tmp/market-sentiment-pg17-data -l /tmp/market-sentiment-pg17.log -o '-h 127.0.0.1 -p 55447 -k /tmp' start
export PATH="/tmp/market-sentiment-venv/bin:/tmp/market-sentiment-pg17/bin:$PATH"
createdb -h 127.0.0.1 -p 55447 sentiment_test
export TEST_DATABASE_URL="postgresql+psycopg2://$(id -un)@127.0.0.1:55447/sentiment_test"
python -m pytest -q
python -m scripts.check_filing_database --pg-bin /tmp/market-sentiment-pg17/bin --output /tmp/database-acceptance.json
```

The test helpers own random schemas/databases, perform explicit migration setup
and clean only their own resources. If manually starting an API on a **new
disposable** database, explicitly select it before migrating; these commands are
not approval to upgrade an existing personal/live database:

```bash
export DATABASE_URL="$TEST_DATABASE_URL"
python -m backend.migrations                 # application revisions 1–4
python -m backend.checkpoint_migrations      # separate checkpoint revision 2
python -m scripts.ingest                    # deterministic DATA_MODE=demo seed
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Optional explicit model preparation and subsequent offline verification:

```bash
python -m scripts.setup_filing_model --directory /tmp/market-sentiment-bge --download
python -m scripts.setup_sentiment_model --directory /tmp/market-sentiment-model --download
python -m scripts.check_filing_embeddings --directory /tmp/market-sentiment-bge --output /tmp/bge-acceptance.json
python -m scripts.check_sentiment_model --directory /tmp/market-sentiment-model --output /tmp/sentiment-acceptance.json
python -m scripts.evaluate_sentiment --directory /tmp/market-sentiment-model --output /tmp/sentiment-evaluation.json
python -m scripts.evaluate_filings_v2 --model-directory /tmp/market-sentiment-bge --output /tmp/filing-retrieval.json
# --check additionally enforces pending human/ranking acceptance; do not bypass it for release.
python -m scripts.backtest_signals --output /tmp/backtest-reproduction.json
cmp /tmp/backtest-reproduction.json data/processed/backtest_metrics.json
python -m scripts.evaluate_news --check --output /tmp/news-evaluation.json
python -m scripts.evaluate_portfolio_demo --output /tmp/portfolio-demo.json
cmp /tmp/portfolio-demo.json data/processed/portfolio_descriptive_demo.json
python -m pip check
python -m compileall -q backend scripts tests
pipx run --spec pip-audit==2.10.1 pip-audit -r requirements-bootstrap.lock -r requirements.lock -r requirements-embeddings.lock --disable-pip --no-deps --format json --output /tmp/dependency-audit.json
```

Browser prerequisites: Node 20 and Playwright 1.65.1/Chromium, explicitly installed
if absent. Run public harnesses separately to preserve the existing rate limit:

```bash
npm install --prefix /tmp/market-sentiment-browser playwright@1.65.1
node /tmp/market-sentiment-browser/node_modules/playwright/cli.js install chromium
export NODE_PATH=/tmp/market-sentiment-browser/node_modules
python -m scripts.check_application_browsers
python -m scripts.check_application_browsers --public-demo --harness sentiment
python -m scripts.check_application_browsers --public-demo --harness portfolio
python -m scripts.check_application_browsers --public-demo --harness screening
python -m scripts.check_research_resume
for f in backend/static/*.js scripts/*.cjs; do node --check "$f" || exit; done
docker compose --env-file .env.example --profile automation config --quiet
docker compose --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml config --quiet
docker compose --env-file .env.example -f docker-compose.yml -f docker-compose.rag.yml config --quiet
docker compose --env-file .env.example -f docker-compose.yml -f docker-compose.sentiment.yml config --quiet
```

When available, run Docker smoke tests only with a new disposable project and
never an existing financial-data volume. After local verification, stop only the
owned cluster with `pg_ctl -D /tmp/market-sentiment-pg17-data stop -m fast`.

## File map, continuation and suggested commits

- `backend/sentiment/`: observation, model manifest/inference, deterministic
  classification/history, typed API and fictional demo.
- `backend/portfolio*.py`: journal/FIFO, private APIs, performance, allocation,
  scoped research and independent fictional database.
- `backend/migrations/v003_news.py`, `v004_portfolios.py`: frozen forward revisions;
  runtime model metadata and revision verifier updated.
- `backend/checkpoint_migrations/v002_serializer.py`, `serializer_review.json`:
  reviewed saver transition; checkpointing/CLI and dependency pins/lock updated.
- `backend/agents/`: four existing domains, tools, capability scoping,
  deterministic evidence validation, versioned cache identity and SSE integration.
- `backend/main.py`, `schemas.py`, `access.py`, `news_cache.py`, `screening.py`:
  routers/contracts/private caching, accepted-news capture and shared UTC cutoff fix.
- `backend/static/{sentiment,portfolio}.js`, dashboard and existing transfer
  handlers: responsive workspaces and explicit demo-state reset.
- `scripts/{setup_sentiment_model,classify_news_sentiment,check_sentiment_model,
  evaluate_sentiment,evaluate_portfolio_demo}.py`, two new `.cjs` browser harnesses,
  helper/ingest updates; focused sentiment/portfolio/performance and native DB tests.
- New sentiment fixture/evaluation, security audit and portfolio descriptive
  artifact; README, architecture, handoff, two methodology docs, security review,
  `.env.example`, Compose optional overlay and hosted CI definition.

Remaining release gates: 287 independent human filing judgments; approved
real-company and live-provider verification; Docker builds/runtime smoke tests;
hosted CI. Sentiment labels also await independent review. Monitor the temporary
meteorjson upstream support horizon (May 31, 2027) and re-audit before release.

Continuation: read the latest handoff and these methodology docs; inspect the
uncommitted diff. Restore disposable resources only if absent. Complete the open
acceptance gates when authorized/available; do not restart implemented technical,
screening or RAG work. No additional specialist agent is needed.

Suggested commit messages (none created):

1. `fix: remove vulnerable serializer through supported LangGraph upgrades`
2. `feat: persist news and add local financial sentiment analytics`
3. `feat: add private FIFO portfolio accounting and risk research`
4. `test: verify offline sentiment and portfolio workflows and document limits`
