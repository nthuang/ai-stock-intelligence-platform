# Live validation approval matrix

December 19, 2026. Both Yahoo passes and both SEC stages are complete.
See the [verified results and restart instructions](research-development-handoff.md#completed-sec-filing-pilot).
No further requests are approved. Keep the live API stopped because its
startup refresh and some endpoints can request market data.

| Provider / activity | Bounded proposed scope | Approval / result |
| --- | --- | --- |
| Yahoo Finance | AAPL/MSFT/NVDA plus SPY/QQQ, one initial refresh and one incremental repeat; inspect transport attempts | Complete, 10 logical downloads and 18 HTTP attempts (12 + 6), approval spent |
| SEC structured facts | Three CIK identities and bounded companyfacts refresh, shared daily cap 30 including retries | Complete, 7 logical reads and 7 physical attempts, approval spent |
| SEC filing HTML | Six pinned primary documents across three issuers | Complete, 6 logical and 6 physical reads, 0 metadata reads, shared SEC count 7 → 13 of 30, approval spent |
| Yahoo current snapshots | AAPL/MSFT/NVDA only, up to 3 logical profiles and 15 total physical dispatches | Proposed, separate approval and transport guard required |
| Independent NVDA check | One independent source, November 20 and 23 only | Proposed separately, no source contacted |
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

## Completed SEC filing pilot

The approved runner pinned CIKs, forms, accessions and primary URLs.
Fresh cached submissions supplied all metadata. The December 19 UTC
SEC ledger rose from 7 to 13 physical attempts out of 30. Six logical
HTML reads used six dispatches, with no retries or metadata refreshes.
The AAPL quarterly parse initially failed on a detached hidden descendant.
The resume reused the saved bytes before requesting the remaining five.
Keep filings-first.json and filings-resume.json private. No new requests
during recovery. Never rerun this authorization or reset the counters.

| Ticker | Form | Accession | Report end | Filed | Accepted UTC |
| --- | --- | --- | --- | --- | --- |
| AAPL | 10-K | 0000320193-26-000026 | 2026-09-26 | 2026-11-03 | 13:05:15 |
| AAPL | 10-Q | 0000320193-26-000020 | 2026-06-27 | 2026-07-31 | 10:01:02 |
| MSFT | 10-Q | 0001193125-26-436133 | 2026-09-30 | 2026-10-28 | 20:07:39 |
| MSFT | 10-K | 0001193125-26-323660 | 2026-06-30 | 2026-07-29 | 20:08:01 |
| NVDA | 10-Q | 0001045810-26-000101 | 2026-10-25 | 2026-12-09 | 21:41:29 |
| NVDA | 10-Q | 0001045810-26-000075 | 2026-07-26 | 2026-08-26 | 20:36:00 |

See [document checks and retrieval results](financial-rag.md#stored-sec-pilot-verified-december-19-2026).
The pilot-only schemas, pgvector and corrected index are installed and
backed up. Leave the older extraction intact. Review the [real questions
and passages](review-packets/sec-real-v1.html) separately from the fixtures.

## Proposed Yahoo current snapshots

Await explicit approval. Allow one sequential current equity profile each
for AAPL, MSFT and NVDA in the isolated pilot. No price history, benchmarks,
SEC activity, live API startup or automatic repeat. First add and test
a bounded runner offline. The existing refresh_market_snapshot uses
get_info(), which can combine multiple responses. The daily 20 UTC
profile reservations do not bound HTTP attempts. Preserve the 24-hour
cache and ledger. Cap the proposed run at three logical profiles and 15
physical dispatches total including cookie and crumb, ten seconds each.
Disable retries and redirects, count before dispatch, restrict hosts and
resources and stop on errors, unexpected fan-out, identity mismatch,
throttling or incomplete provenance. Retain a private audit even on failure.

Require the same verified issuer and snapshot for finite positive price
and outstanding shares. Confirm the fields come from a synchronized source
before accepting a merged profile. Require EQUITY, matching USD, dated
quote no more than seven days old and never in the future, and statement
end within 550 days. Record retrieval and market times, share provenance,
snapshot ID and source accessions. Current snapshots never apply to
historical cutoffs. Independently reproduce each available result and
check the unavailable cases, dashboard and screening from storage.

The December 18 closes and SEC period-end shares cannot establish current
capitalization. The stored TTM selections use different full fiscal years.
The following coverage is conditional on a valid new snapshot.

| Existing statement inputs | Potential coverage | Remaining gaps |
| --- | --- | --- |
| Net income, sales, book equity | All three for market cap, trailing P/E, P/S, P/B and earnings yield | No synchronized price/share observation yet |
| Operating cash flow less capex | AAPL and MSFT for price/FCF and FCF yield | NVDA productive assets are broader than mapped capex |
| Complete debt, cash and EBITDA proxy | NVDA for simplified EV, EV/revenue and EV/EBITDA | AAPL and MSFT lack DebtCurrent. Current maturities are insufficient. MSFT also lacks mapped D&A. |

NVDA annual net debt is −$2.137B. The existing EBITDA proxy is operating
income $130.387B plus D&A $2.843B, or $133.230B. Keep the existing
definitions and denominator checks. Do not fill gaps with estimates.

### Separate NVDA observation check

Seek separate permission for one two-session lookup from an independent
exchange or licensed source, with a named endpoint and attempt limit agreed
before use. Compare November 20 and 23, 2026 regular-session NVDA closes
($125.53 → $165.05, +31.48%) and volume. Verify listing, dates, exchange
timezone, USD, raw versus adjusted basis, splits, other corporate actions
and any corrections. Preserve the original observations and record both
sources and retrieval dates. Leave the move flagged if unresolved.

## Later stages requiring their own approval

For a separate filing-aware Groq review, candidate prompts include
“What supply-chain risks does Apple's annual filing identify?”,
“What does Microsoft's MD&A establish about capital spending, and what
amounts cannot be verified from these excerpts?” and “How does NVIDIA's
export-control discussion compare immediately before and after the
December acceptance time?” Require scoped quotes, cutoff checks and
abstention. Agree the question list before execution. These examples
do not extend the existing seven-question proposal.

```bash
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

Keep personal holdings, keys, source HTML and backups outside the repository.
Historical checklist setup and ingestion commands are superseded for this
database. No stage above authorizes another market refresh or filing download.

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
