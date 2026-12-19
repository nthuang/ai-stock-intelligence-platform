# Live validation approval matrix

December 18 Pacific update. Both Yahoo passes and the SEC structured facts pilot are complete.
See the [verified results and restart instructions](research-development-handoff.md#completed-sec-structured-facts-pilot).
No additional requests are approved. Do not
start DATA_MODE=live API as a supposedly read-only pilot: startup refresh and
some endpoints can request market data.

| Provider / activity | Bounded proposed scope | Approval / result |
| --- | --- | --- |
| Yahoo Finance | AAPL/MSFT/NVDA plus SPY/QQQ, one initial refresh and one incremental repeat; inspect transport attempts | Complete, 10 logical downloads and 18 HTTP attempts (12 + 6), approval spent |
| SEC structured facts | Three CIK identities and bounded companyfacts refresh, shared daily cap 30 including retries | Complete, 7 logical reads and 7 physical attempts, approval spent |
| SEC filing HTML | At most two documents/company, six total initial, recent submissions only, up to three metadata reads if expired | Pending / not run |
| Groq | Seven existing representative questions, sequential, existing model, at most two model attempts/question and daily cap 20 | Pending / not run |
| Tavily | Three company queries, one repeat cache check, daily cap 6 physical attempts | Pending / not run |
| Yahoo RSS | One bounded query/company, record actual attempts separately | Pending / not run |
| Gmail | One approved recipient/manual delivery and controlled duplicate check | Pending / not run |

Provider-specific quotas bound attempts; an application request can fan out into
several network attempts. Stop on an unexpected budget increase, 403/429 cooldown,
schema drift or ambiguous source identity. Do not reset budgets to finish a pilot.

## December 18 market preflight

The December 11 temporary cluster was unavailable. The operator approved a
new persistent replacement, `market_pilot_20261218_recovery`. Preserve the
original name `market_pilot_20261211_ready`. Do not initialize either again.

The market runner now writes one JSON artifact per invocation, including
incomplete runs. It counts yfinance downloads separately from curl session
dispatches, including cookie, crumb and chart requests. The sequential audit
session limits each dispatch to ten seconds, disables redirects and curl
retries, and stops on a denied request or unexpected status. A conservative
pilot ceiling of 15 dispatches per invocation is separate from the Yahoo
profile quota. A second full-history download for a revision requires review.
Treat any interrupted run as potentially partially written. Inspect its JSON
and database before proceeding. Do not retry automatically.

Adjusted closing prices and distributions/splits are captured in the local
artifact for review. The database retains the existing OHLCV basis. Returns
are price returns. Compare the overlapping adjustment factors and dated actions
before accepting an incremental pass. The runner checks completed-session
coverage, the 50-session mean, RSI consistency with the screen, cutoff dates
and 21-session returns/drawdown plus 60-session risk against both benchmarks.
These checks do not prove point-in-time availability of revised history.

## SEC structured facts completed

One authorized invocation of scripts.approved_pilot with stage and
approved-stage both set to facts wrote private `$ROOT/facts-first.json`.
Do not rerun it. The seven cold resources were the common company_tickers
mapping and companyfacts and submissions JSON for each of AAPL, MSFT and
NVDA. All passed the issuer checks. The UTC December 19 budget went from
zero to seven physical attempts, with zero retries or throttles. No filing
HTML, market snapshots or other external services were accessed. See the
[accounting checks and limitations](research-development-handoff.md#completed-sec-structured-facts-pilot).

## Proposed SEC filing pilot

**Separate approval required.** Limit the run to the six recent primary HTML
documents in the following table. Confirm the selected accessions again
before any document request. The existing selector takes the latest two
eligible filings per issuer across forms, so two NVDA 10-Qs qualify.

| Ticker | Form | Accession | Report end | Filed | Accepted UTC |
| --- | --- | --- | --- | --- | --- |
| AAPL | 10-K | 0000320193-26-000026 | 2026-09-26 | 2026-11-03 | 13:05:15 |
| AAPL | 10-Q | 0000320193-26-000020 | 2026-06-27 | 2026-07-31 | 10:01:02 |
| MSFT | 10-Q | 0001193125-26-436133 | 2026-09-30 | 2026-10-28 | 20:07:39 |
| MSFT | 10-K | 0001193125-26-323660 | 2026-06-30 | 2026-07-29 | 20:08:01 |
| NVDA | 10-Q | 0001045810-26-000101 | 2026-10-25 | 2026-12-09 | 21:41:29 |
| NVDA | 10-Q | 0001045810-26-000075 | 2026-07-26 | 2026-08-26 | 20:36:00 |

Plan for six HTML reads plus zero to three submissions JSON reads if the
24-hour cache expires. Stored CIKs eliminate a new mapping read. No archive
pagination, attachments, amendments or companyfacts repeat. Before execution
pin the approved accessions in the runner and stop on selection drift or
provider failure. Check the shared budget first. Use at most 30 physical
attempts per UTC day including retries across both stages, at least 0.55 s
between attempts and at most three attempts per resource. A 403 or 429
stops the run and sets the shared ten-minute cooldown. Never reset counters.

The local hash-verified BGE profile passed synthetic inference and chunk
checks. pgvector 0.8.2 is available but not enabled. Include explicit
pilot-only extension, corpus and index setup in the next approval. Do not
run any setup on stock-review. Test retrieval under one frozen snapshot
with keyword, semantic and hybrid queries. Evaluate exact quotations,
section, document, acceptance cutoff and abstention. Suggested questions

- AAPL — Which products and services does the annual Business section describe?
- MSFT — What does management say about capital spending in each period?
- NVDA — Which supply or customer concentration risks appear in each quarter?

Do not infer a risk disappeared when a quarterly report omits the section.
Keep this evaluation separate from the fictional benchmark. No LLM approval
is included.

## Later stages requiring their own approval

SEC HTML additionally requires explicit optional schema setup on the pilot DB and
already provisioned BGE assets (no downloads at API startup):

```bash
# Only after filing approval, with stored.sh sourced in a separate shell.
# Check the database, budget and private identity first. Keep the UI read-only.
unset PGOPTIONS
export PATH="$ROOT/filing-venv/bin:$PATH"
python -m scripts.setup_filing_schemas --database-url-env PILOT_DATABASE_URL
# After separate SEC HTML approval:
python -m scripts.approved_pilot --stage filings --approved-stage filings --database-url-env PILOT_DATABASE_URL --model-directory "$ROOT/bge" --output "$ROOT/filings-first.json"
python -m backend.filings.indexing --database-url-env PILOT_DATABASE_URL --model-directory "$ROOT/bge" --max-chunks 2000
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

Keep the isolated pilot free of personal holdings and credentials. Follow
[native setup](sentiment-portfolio-verification.md) for background. Use the persistent pilot paths above. The temporary paths
in the historical RAG checklist may no longer exist.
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
disposable environment before fetching. The Yahoo approval has been consumed.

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
