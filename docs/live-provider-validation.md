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
