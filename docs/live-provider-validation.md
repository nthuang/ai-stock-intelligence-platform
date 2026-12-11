# Live validation approval matrix

All live-provider steps remain **pending separate explicit approval**. No live
financial data, news, AI or email request was made in this release cycle. Do not
start DATA_MODE=live API as a supposedly read-only pilot: startup refresh and
some endpoints can request market data.

| Provider / activity | Bounded proposed scope | Approval / result |
| --- | --- | --- |
| Yahoo Finance | AAPL/MSFT/NVDA plus SPY/QQQ, one initial refresh and one incremental repeat; inspect transport attempts | Pending / not run |
| SEC structured facts | Three CIK identities and bounded companyfacts refresh, shared daily cap 30 including retries | Pending / not run |
| SEC filing HTML | At most two documents/company, six total initial, recent submissions only | Pending / not run |
| Groq | Seven existing representative questions, sequential, existing model, at most two model attempts/question and daily cap 20 | Pending / not run |
| Tavily | Three company queries, one repeat cache check, daily cap 6 physical attempts | Pending / not run |
| Yahoo RSS | One bounded query/company, record actual attempts separately | Pending / not run |
| Gmail | One approved recipient/manual delivery and controlled duplicate check | Pending / not run |

Provider-specific quotas bound attempts; an application request can fan out into
several network attempts. Stop on an unexpected budget increase, 403/429 cooldown,
schema drift or ambiguous source identity. Do not reset budgets to finish a pilot.

## Pilot preparation

December 11: `scripts.approved_pilot` is now prepared and its scope/DSN guards
are regression tested. Only its offline `init` stage was run, on the new owned
`market_pilot_20261211_ready` database. No provider stage was run. Initialization
creates application schema, three-company membership and an isolated-pilot marker;
it refuses existing tables. Subsequent stages reject unexpected membership or any
portfolio rows. CLI acknowledgment does not replace approval in this conversation.

Exact WSL/Linux commands, from the repository, using the prepared owned cluster
(restart it only if present; restore ephemeral resources only if absent):

```bash
export PYTHON_DOTENV_DISABLED=1 PORTFOLIO_LLM_ENABLED=false
export PATH="/tmp/market-sentiment-venv/bin:/tmp/market-sentiment-pg17/bin:$PATH"
export PILOT_DATABASE_URL="postgresql+psycopg2://$(id -un)@127.0.0.1:55447/market_pilot_20261211_ready"
# Already initialized in this cycle: do NOT run init against existing tables.
# For a NEW differently named market_pilot_* DB only:
# python -m scripts.approved_pilot --stage init --database-url-env PILOT_DATABASE_URL --output /tmp/pilot-init-new.json

# Execute EACH following command only AFTER that specific provider approval.
python -m scripts.approved_pilot --stage market --approved-stage market --database-url-env PILOT_DATABASE_URL --output /tmp/pilot-market-first.json
python -m scripts.approved_pilot --stage facts --approved-stage facts --database-url-env PILOT_DATABASE_URL --output /tmp/pilot-facts-first.json
```

Market stage requests only AAPL/MSFT/NVDA/SPY/QQQ via existing bounded transport;
it does not overwrite regression CSVs. Internal Yahoo transport can issue multiple
HTTP attempts per logical symbol; do not call five logical downloads five HTTP
requests. A second incremental pass requires the approved repeat scope and a new
output filename. Facts stage uses the shared SEC daily cap 30. Set a real SEC
contact privately after approval; credentials remain in the shell/secret store.

SEC HTML additionally requires explicit optional schema setup on the pilot DB and
already provisioned BGE assets (no downloads at API startup):

```bash
python -m scripts.setup_filing_schemas --database-url-env PILOT_DATABASE_URL
# After separate SEC HTML approval:
python -m scripts.approved_pilot --stage filings --approved-stage filings --database-url-env PILOT_DATABASE_URL --model-directory /tmp/market-sentiment-bge --output /tmp/pilot-filings-first.json
python -m backend.filings.indexing --database-url-env PILOT_DATABASE_URL --model-directory /tmp/market-sentiment-bge --max-chunks 2000
# After separate Groq approval, with its existing key/model configured privately:
python -m scripts.approved_pilot --stage groq --approved-stage groq --database-url-env PILOT_DATABASE_URL --output /tmp/pilot-groq-first.json
# After separate Tavily approval (RSS fallback is disabled in this stage):
python -m scripts.approved_pilot --stage tavily --approved-stage tavily --database-url-env PILOT_DATABASE_URL --output /tmp/pilot-tavily-first.json
# After separate Yahoo RSS approval (three feeds only, no Tavily request):
python -m scripts.approved_pilot --stage rss --approved-stage rss --database-url-env PILOT_DATABASE_URL --output /tmp/pilot-rss-first.json
# Local stored-excerpt inference after news approval/retrieval; no provider request:
python -m scripts.classify_news_sentiment --directory /tmp/market-sentiment-model --database-url-env PILOT_DATABASE_URL --limit 100
```

Groq stage uses seven bounded public-company questions, at most two model calls per
question and persistent daily cap 20, with live news disabled. The operator must
inspect partial failures, numbers and citations; a completed CLI is not acceptance.
RSS stage is one explicit feed attempt per company; retain its artifact and do not
silently loop/retry. Output paths refuse overwrite. Do not run the live API simply
to inspect pilot data, because its refresh loop has a separate Yahoo workload.

Gmail delivery remains manual in the existing n8n editor: import a new inactive
workflow, select the existing OAuth credential without exporting it, enter the
approved recipient privately, inspect the three HTTP headers/URLs, then click
Execute Workflow once only after Gmail approval. See operations.md for leases,
acknowledgment ambiguity and duplicate checks. There is deliberately no unattended
email-sending pilot command.

Use a new empty disposable database with no personal holdings/credentials. Follow
[native setup](sentiment-portfolio-verification.md) and explicitly migrate/setup
filing schemas. Use current `/tmp/market-sentiment-*` paths if present; older
technical-cycle paths in the historical RAG checklist may no longer exist.
Record actual source accession/form/acceptance timestamps; latest two filings
can both be quarterly. Configure a real SEC contact identity privately after
approval. Exact filing commands and six-document cap remain in
[the RAG operator checklist](financial-rag-operator-checklist.md).

For Yahoo/structured facts, first inspect CLI bounds with:

```bash
PYTHON_DOTENV_DISABLED=1 python -m scripts.refresh_fundamentals --help
PYTHON_DOTENV_DISABLED=1 python -m scripts.refresh_filings --help
```

Do not execute defaults blindly: market refresh follows the monitored universe
and can include benchmarks. Configure only the approved pilot symbols in the
disposable environment before fetching. No live pilot runner is approved yet.

Validate Yahoo OHLCV inequalities/positivity, missing sessions, exchange calendar,
adjusted price/action metadata, provisional endpoints, revisions, incremental
refresh and actual benchmark dates before computing indicators/risk. For SEC,
compare selected annual/quarterly/TTM source facts against the actual filings:
units, period durations, acceptance times, amendments, cash-flow sign conventions
and denominator availability. Log discrepancies; never invent accounting fixes.

For RAG, record raw/canonical hashes, parsed Business/Risk/MD&A coverage, failures,
actual token-aware chunks/offsets, BGE identity, pgvector snapshots, all three
retrieval modes and exact quotations under strict acceptance-time cutoffs.
Store real-pilot questions/judgments outside the frozen fictional corpus. Initial
question templates: business revenue sources; supplier/customer concentration;
management capital expenditure discussion. They are questions, not invented disclosures.

For Groq use the existing seven example questions in the task request, with the
actual pilot cutoff/source snapshot, original configured model and bounded shared
budgets. Inspect correct agent routing, deterministic numbers, exact cited text,
missing data, conditional paths, SSE, cache hit/miss, interrupted recovery and
partial failures. Save sanitized request/result/source IDs, provider attempt counts
and reviewer notes. Never export personal portfolio data; PORTFOLIO_LLM_ENABLED
stays false. Deterministic tests do not prove live model factual accuracy.

For news, preserve relevance/category/duplicate/publication/first-observed times,
then run explicit local classification on stored excerpts only. Describe general
text tone, not company-targeted implications or returns. No historical backfill
can be called strict as-observed history. Gmail import/testing instructions are
in [operations](operations.md); sending needs its own approval.

## Independent review

Read-only packets: [287 filing judgments](review-packets/filings.html) and
[17 sentiment cases](review-packets/sentiment.html), grouped into batches of 20.
They include exact source fields and proposed grades but write no approvals.
Regenerate into a new destination with:

```bash
python -m scripts.export_independent_review --output-directory /tmp/market-review-new
```

For filings, record your decisions in the existing review JSON following
filing-relevance-review.md. For sentiment, record a separate review JSON with
fixture version/hash, case ID, human label/status, reviewer and notes; preserve
the original fixture and actual prediction artifact. No sentiment human-reviewed
evaluation is claimed until those decisions exist and are evaluated separately.
Never tune on held-out questions or overwrite proposed grades.
