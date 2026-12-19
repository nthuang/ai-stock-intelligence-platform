# Live validation approval matrix

December 19, 2026. Yahoo history, SEC facts and filings, equity snapshots and the news pilot are complete.
See the [verified results and restart instructions](research-development-handoff.md#completed-news-and-sentiment-pilot).
No further requests are approved. Keep the live API stopped because its
startup refresh and some endpoints can request market data.

| Provider / activity | Bounded proposed scope | Approval / result |
| --- | --- | --- |
| Yahoo Finance | AAPL/MSFT/NVDA plus SPY/QQQ, one initial refresh and one incremental repeat; inspect transport attempts | Complete, 10 logical downloads and 18 HTTP attempts (12 + 6), approval spent |
| SEC structured facts | Three CIK identities and bounded companyfacts refresh, shared daily cap 30 including retries | Complete, 7 logical reads and 7 physical attempts, approval spent |
| SEC filing HTML | Six pinned primary documents across three issuers | Complete, 6 logical and 6 physical reads, 0 metadata reads, shared SEC count 7 → 13 of 30, approval spent |
| Yahoo current snapshots | AAPL/MSFT/NVDA only, up to 3 logical profiles and 15 total physical dispatches | Complete, 3 logical, 5 physical, 0 retries, approval spent |
| Independent NVDA check | Tiingo end-of-day, NVDA November 20 and 23 only | Proposed separately, no source contacted |
| Groq | Seven questions, up to 14 logical completions and 14 total HTTP attempts, within existing daily cap 20 | Proposed separately, no calls made |
| Tavily | Three exact searches, one cache-only repeat | Complete, 3 logical and 3 HTTP attempts, 0 additional for cache, approval spent |
| Yahoo RSS | Three US English feeds | Complete, 3 logical and 3 HTTP attempts, approval spent |
| Local sentiment | At most 100 eligible observations, pinned CPU model | Complete, 27 classified, second pass added 0, no downloads |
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

## Completed news and sentiment pilot

The December 19 authorization is spent. Do not rerun these stages after
cache expiry. The isolated pilot already had the required schemas. Verify
the [private recovery record](research-development-handoff.md#completed-news-and-sentiment-pilot)
and [classification methodology](financial-sentiment.md#real-news-pilot-december-19-2026).

- Tavily basic news searches used “Apple AAPL stock news”, “Microsoft MSFT
  stock news” and “Nvidia NVDA stock news”, December 18 exchange session,
  at most ten candidates and five selected per issuer. The day and month
  ledger counters each went from 0 to 3. The pilot used three of its
  three attempts within the six-search daily ceiling.
- Yahoo RSS used one US English feed per ticker on December 19. No fallback,
  article requests or redirects. All six provider dispatches returned 200.
  No other provider requests. Fixed HTTPS destinations, zero transport
  retries, no environment proxy discovery, 512,000-byte response ceiling.
- The approved runner reserves logical and HTTP slots before each operation
  using distinct ExecutionJournal records approved-news-v1-tavily and
  approved-news-v1-rss. Six slots per journal represent three logical
  operations plus their three physical attempts. Never count both as HTTP.
  Never clear the ledger to retry. Provider errors end the stage. Private
  artifacts news-tavily-v1.json and news-rss-v1.json have no credentials.
- AAPL's one authorized repeat used its actual article and identical original
  retrieval timestamp. Cache-only reads return on a miss without reserving
  quota or contacting providers. Two positive entries had six-hour TTLs,
  NVDA's empty result 15 minutes. The stored journal of article observations
  survives expiry. A cache hit does not refresh publication or observation time.
- Sentiment files were recovered from the stopped local optional-model
  container and verified against all four manifest hashes. No model download
  is required. Human review is outstanding.

## Proposed Groq research pilot

Separate permission required. Do not use the old Groq CLI as-is. First
test the approved question allowlist, transport metering, zero-retry policy,
and per-question budgets offline. The live-model feature gate currently
requires live mode while the read-only headline adapter uses stored mode.
Provide an explicit stored-evidence path for this CLI before dispatch.
Do not enable live news, start the live API or permit extra provider
requests. Preserve the existing LangGraph supervisor, specialist graphs,
LangChain tools and configured model.

| Question | Scope | Maximum completions |
| --- | --- | ---: |
| Analyze AAPL trend and momentum from closed sessions. Where do RSI and moving averages disagree? | Technical | 1 |
| Analyze MSFT revenue growth and margins. Which fiscal periods support the comparison? | Fundamental | 1 |
| Explain how a higher discount rate changes the supplied AAPL hypothetical FCFF example. Which inputs are assumptions? | Fundamental with explicit reviewed hypothetical fixture and deterministic DCF | 2 |
| What supply-chain risks does Apple's annual filing describe? Cite the exact filing evidence. | Fundamental with pinned filing retrieval | 2 |
| Analyze stored MSFT news and sentiment coverage. Which headlines have mixed implications? | News and sentiment | 2 |
| Analyze NVDA historical volatility, beta and drawdown relative to SPY. Flag the unresolved November move. | Risk | 1 |
| Analyze AAPL across technical conditions, reported earnings, stored news tone and historical risk. Identify evidence gaps. | All four specialists | 5 |

Seven sequential workflows, ten first specialist turns plus at most four
optional tool-follow-up completions in total. Each completion permits at
most one HTTP POST. Hard ceiling 14 logical and 14 physical, shared UTC
day cap 20 and existing monthly quota. No retries, redirects, probes,
repair calls, tracing exports, personal portfolios, email or unrelated
data access. Use the existing 2,000 output-token limit per call. Count
before dispatch and stop on unexpected scope, failure or rate limiting.

Freeze an aware cutoff after news classification, exact filing snapshot,
market session, news/model identities and input fingerprints. Enforce
historical unavailability of current-only valuation snapshots. Send only
reviewed company evidence and explicit hypothetical inputs. Expose no
private credentials, holdings, raw HTML or private review decisions.
One cache-only repeat of a completed identical question may reuse the
five-minute research cache. Block transport on miss. Interrupt and resume
one workflow at a durable checkpoint within the same budget. Never replay
an ambiguous dispatch. Verify citations, exact SEC spans, attribution,
periods, deterministic numbers, missing evidence and unsupported claims.
Record attempted, accepted and rejected findings separately. A deterministic
fallback or partial result does not establish model quality.

Gmail delivery remains manual in the existing n8n editor: import a new inactive
workflow, select the existing OAuth credential without exporting it, enter the
approved recipient privately, inspect the three HTTP headers/URLs, then click
Execute Workflow once only after Gmail approval. See operations.md for leases,
acknowledgment ambiguity and duplicate checks. There is deliberately no unattended
email-sending pilot command.

Keep personal holdings, keys, source HTML and backups outside the repository.
Historical checklist setup and ingestion commands are superseded for this
database. No stage above authorizes another market refresh or filing download.

Delivery procedures remain in [operations](operations.md). Gmail requires
independent permission.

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
