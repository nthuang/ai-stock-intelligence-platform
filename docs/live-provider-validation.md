# Live validation approval matrix

December 19, 2026. Yahoo history, both SEC stages and Yahoo snapshots are complete.
See the [verified results and restart instructions](research-development-handoff.md#completed-yahoo-snapshot-pilot).
No further requests are approved. Keep the live API stopped because its
startup refresh and some endpoints can request market data.

| Provider / activity | Bounded proposed scope | Approval / result |
| --- | --- | --- |
| Yahoo Finance | AAPL/MSFT/NVDA plus SPY/QQQ, one initial refresh and one incremental repeat; inspect transport attempts | Complete, 10 logical downloads and 18 HTTP attempts (12 + 6), approval spent |
| SEC structured facts | Three CIK identities and bounded companyfacts refresh, shared daily cap 30 including retries | Complete, 7 logical reads and 7 physical attempts, approval spent |
| SEC filing HTML | Six pinned primary documents across three issuers | Complete, 6 logical and 6 physical reads, 0 metadata reads, shared SEC count 7 → 13 of 30, approval spent |
| Yahoo current snapshots | AAPL/MSFT/NVDA only, up to 3 logical profiles and 15 total physical dispatches | Complete, 3 logical, 5 physical, 0 retries, approval spent |
| Independent NVDA check | Tiingo end-of-day, NVDA November 20 and 23 only | Proposed separately, no source contacted |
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

## Completed Yahoo current snapshots

The snapshots stage of scripts.approved_pilot was authorized once and is
spent. Do not repeat it when quotes expire. The ordinary get_info() path
can combine responses and does not enforce this pilot's physical cap.
Use the [snapshot handoff](research-development-handoff.md#completed-yahoo-snapshot-pilot)
for prices, private artifacts and restart instructions.

On December 19 UTC the persistent snapshot-v1:profiles and yahoo:2026-12-19
counters reached 3. The snapshot-v1:http counter reached 5 of 15. SEC
remained at 13. The cookie bootstrap returned its expected 404, followed
by a 200 crumb and three 200 v7 quotes. No redirects, retries, enrichment,
history, benchmarks or other providers. Each dispatch was charged before
sending under the existing Yahoo lock. A consumed or interrupted run cannot
automatically start again. Never reset those keys.

All three NasdaqGS equities returned positive USD prices and outstanding
shares in the same response. The market was closed. No distinct effective
date for shares was provided. The adapter checks issuer, exchange, time
zone, trading session, maximum quote age seven days and consistency with
provider capitalization (0.5% pilot rejection threshold). The application
retains the 24-hour cache, matching statement currency, 550-day statement
limit and exclusion at explicit historical cutoffs.

## Separate NVDA observation check

Propose one authenticated Tiingo end-of-day GET for NVDA only, path
`/tiingo/daily/NVDA/prices`, startDate=2026-11-20 and endDate=2026-11-23.
Require account access and separate approval first. Availability for this
account has not been checked. One logical request and one HTTP attempt,
no redirect, retry, alternate source or provider correction lookup.
Use a private credential header and keep the response private.

Compare raw close, adjusted close, volume, adjusted volume if present,
splitFactor and divCash against the original Yahoo audit, matching USD,
listing and exchange session dates. Check the November 20 and 23 movement
from $125.53 to $165.05 (+31.48%). Distinguish adjustment conventions from
price corrections. Preserve both timestamps and any revision metadata.
A discrepancy alone cannot identify a correction. Leave it unresolved
pending separate review and preserve the original observations.

## Proposed bounded financial news and sentiment stage

No provider or model download has been authorized. Before dispatch, test
physical request accounting offline, including SDK retries, redirects and
failure handling. The existing quota reservation alone cannot prove each
HTTP dispatch. Stop on errors, quota mismatch, unknown fan-out or throttling.
Keep audit artifacts outside Git and exclude secrets and personal holdings.

1. Request independent Tavily approval for three sequential basic news
   searches on the latest completed Nasdaq session. Use “Apple AAPL stock
   news”, “Microsoft MSFT stock news” and “Nvidia NVDA stock news”.
   Ten candidates and five displayed articles per query. No raw articles,
   generated answers, RSS fallback, retries or redirects. Cap this run at
   three HTTP attempts inside the six-attempt daily ceiling. Check the
   first successful cache key once with transport blocked. The current
   runner still needs that explicit repeat check. Default positive TTL
   six hours, empty or developing session up to 15 minutes, failures up to
   60 seconds. Never refill a missing entry during the cache check.
2. Request separate Yahoo RSS approval for three US English headline
   feeds, one per ticker and at most three HTTP attempts total. No article
   fetching, retries or Tavily. Keep RSS feed timing distinct from the
   same-session Tavily filter. Verify provider attribution before storing.
3. Inspect canonical URLs, publisher, headline, excerpt, source category,
   ticker relevance, publication, retrieval and first-observed times.
   Duplicate ticker/URL/content records must remain idempotent. Preserve
   edits as new versions. Inspect normalized headline and near-duplicate
   clusters within 48 hours. Never count syndication as independent evidence.
4. The WSL filing environment has ONNX Runtime 1.32.0 and tokenizers 0.23.3.
   The pinned Xenova DistilRoBERTa sentiment assets were absent from the
   persistent pilot and prior temporary model path. Provision only from
   verified local assets or after separate download approval. Verify the
   manifest hashes and offline acceptance before classifying at most 100
   stored excerpts. No automatic startup download. Retain abstentions.
5. Review the [17 frozen sentiment cases](review-packets/sentiment.html)
   separately from a new real-news packet. Leave human tone, relevance and
   abstention judgments blank for independent review. Evaluate text tone
   only. No return, target-specific or production accuracy claims. A
   retrospective collection cannot supply historical first-observed times.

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
python -m scripts.classify_news_sentiment --directory "$ROOT/sentiment" --database-url-env PILOT_DATABASE_URL --limit 100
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
