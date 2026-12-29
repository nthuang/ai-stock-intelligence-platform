# Live validation approval matrix

December 19, 2026. Yahoo history, SEC facts and filings, equity snapshots and the news pilot are complete.
See the [verified results and restart instructions](research-development-handoff.md#groq-verification).
The bounded Groq pilot is closed. No new external requests are authorized. Keep the live API stopped because its
startup refresh and some endpoints can request market data.

| Provider / activity | Bounded proposed scope | Approval / result |
| --- | --- | --- |
| Yahoo Finance | AAPL/MSFT/NVDA plus SPY/QQQ, one initial refresh and one incremental repeat; inspect transport attempts | Complete, 10 logical downloads and 18 HTTP attempts (12 + 6), approval spent |
| SEC structured facts | Three CIK identities and bounded companyfacts refresh, shared daily cap 30 including retries | Complete, 7 logical reads and 7 physical attempts, approval spent |
| SEC filing HTML | Six pinned primary documents across three issuers | Complete, 6 logical and 6 physical reads, 0 metadata reads, shared SEC count 7 → 13 of 30, approval spent |
| Yahoo current snapshots | AAPL/MSFT/NVDA only, up to 3 logical profiles and 15 total physical dispatches | Complete, 3 logical, 5 physical, 0 retries, approval spent |
| Independent NVDA check | Tiingo end-of-day, NVDA November 20 and 23 only | Proposed separately, no source contacted |
| Groq | Seven questions, up to 14 logical completions and 14 total HTTP attempts, within existing daily cap 20 | Closed, 13 logical and 13 HTTP attempts, no retries, approval spent |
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

## Groq research pilot

**Closed December 19 Pacific. All seven workflows and the blocked cache repeat are spent.** See [workflow results, citations, checks and restart instructions](research-development-handoff.md#groq-verification). The configured and returned model was `openai/gpt-oss-120b`. No further model calls or cache repeats are authorized.

| Stored question | Authorized maximum | Logical | Physical | Outcome |
| --- | ---: | ---: | ---: | --- |
| AAPL technical trend | 1 | 1 | 1 | Partial, two accepted and two rejected |
| MSFT annual fundamentals | 1 | 1 | 1 | Partial, two accepted and two rejected |
| NVDA hypothetical FCFF | 2 | 2 | 2 | Partial, one accepted and one rejected, validated ordering |
| AAPL SEC supply-chain disclosures | 2 | 2 | 2 | Completed with three exact quotes, pinned recovery and validated ordering |
| MSFT news and tone | 2 | 1 | 1 | Output limit, discarded and deterministic fallback only |
| NVDA risk relative to SPY | 1 | 1 | 1 | Completed with four validated findings |
| AAPL comprehensive | 5 | 5 | 5 | Partial, all four domains and validated synthesis, 13 accepted and two rejected |
| Transport-blocked filing repeat | 0 | 0 | 0 | Cache miss, runtime timing defect fixed and verified offline only |
| Total | 14 | 13 | 13 | Unused news allocation retired |

The approved CLI used stored evidence only and the original historical cutoff of 2026-12-19 16:24 UTC. Physical dispatch was limited to one POST per reserved model slot, no retries, redirects, capability probes, tracing exports, external tools or other providers. Per-case and aggregate gp1 counters persisted alongside execution slots, daily cap 20 and monthly accounting. No credential, portfolio or private decision in prompts.

Preflight verified isolation, source totals, corpus pin, previous checksums, a restored pre-run backup, simulated responses, cache and durable failure recovery. The first five workflows used seven HTTP 200 responses. A length-limited news response closed that invocation. The final two previously untouched workflows used six HTTP 200s after matching the exact ledger and finished checkpoints. No retry or budget reset. A truncated 4,999-token response was reconciled once into both pilot usage periods. Total 28,435 tokens. 17.376 seconds cumulative HTTP time. All seven saved reports matched after PostgreSQL restore and dashboard replay. The completed audit and dumps are private. Do not run another Groq stage without new approval.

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

## December 28 separate decisions — nothing authorized

The seven December cases remain closed. Do not rerun scripts.approved_pilot or edit gp1 counters. These proposed limits are independent of the prior runs.

1. **Targeted Groq verification.** New isolated restore, new journal namespace, unchanged openai/gpt-oss-120b and original historical cutoff. Stored-only AAPL technical (1), MSFT margin comparison (1), hypothetical NVDA DCF (2), MSFT news with a quoted headline (2), AAPL comprehensive (5). Maximum 11 logical and 11 physical calls, zero retries or repair, 2,000 output tokens each, no other providers. First rehearse a new allowlist using the production compact prompt, no retired CLI prompts. Require accepted model contributions, citations and separate deterministic supplementation. For actual filing-cache verification, separately include one AAPL filing query (up to 2 additional calls, combined cap 13/13) and one identical blocked repeat only if that filing report completed. Require actual hit, same original model/corpus/fingerprints/findings and zero new attempts. Do not claim credit for synthetic or partial reuse. Stop on a mismatched model, quota denial, ambiguous dispatch or identity drift.
2. **Persistent cached interest.** Separate decision for the recovery pilot only. Inspect the private 62-row manifest and procedure in [operations](operations.md#cached-interest-approval-boundary). Require a fresh verified backup and exact source comparison. No live SEC access, private database or schema changes.
3. **Private migration.** First approve read-only inventory, consistent privileged backups and private restoration to an isolated candidate. Production switchover is a second decision tied to the actual databases, versions, backup digests and rollback proof. Never copy a pilot over the private source.
4. **Independent NVDA check.** Keep the earlier two-session Tiingo proposal pending. No configured access was verified in this offline pass. A separately supplied broker export with USD raw and adjusted prices, volume, session dates, listing, adjustment convention and corporate actions permits offline reconciliation. Preserve both versions and do not correct prices automatically.
5. **Mail.** One manual Gmail message to one approved recipient with stored data and one suppressed duplicate check. No model, news or financial provider calls. Schedule activation needs its own later decision. All refresh jobs remain disabled.

## After targeted Groq verification

The targeted authorization above was used. See the [matched results](research-development-handoff.md#targeted-groq-verification). Keep both Groq journals closed. Each item below needs its own explicit approval. Approving one confers no permission for the others. The independent NVDA observation check also remains pending.

1. **Cached interest only.** Approve a fresh private backup and verified restore followed by a single transactional insert of the 62 manifest rows into `market_pilot_20261218_recovery` on the existing WSL socket. Follow the [cached interest procedure](operations.md#cached-interest-approval-boundary). Require identical source payloads, acceptance dates, units and sorted ID digest, 28 MSFT and 34 NVDA, unchanged 10,102 existing observations and zero replay inserts. Abort on drift. No network, schema change or private stock-review writes.
2. **Read-only stock-review inventory only.** Approve the [operator inventory](operations.md#private-inventory-and-cutover-gates) against the actual local Docker daemon. Record actual project, containers, image versions, volumes and mounts, PostgreSQL databases, owners, schema and extension versions, n8n storage, credential presence and encryption key custody without displaying secrets. The previous inventory timed out. Treat each unknown as unresolved. No service start, data copies, OAuth, migration or configuration edits.
3. **Backups and isolated rehearsal only.** After inventory, agree on source identifiers, a consistent writer pause and private encrypted storage. Approve database, roles, n8n state and recovery-key protection appropriate to the observed deployment. Verify checksums, restore to new isolated storage, test upgrade twice, compare counts, ownership, safeguards and application behavior offline, then restore the untouched backups separately to prove rollback. No active jobs, external delivery, source migration, volume replacement or cutover. Production change requires its own later decision.
4. **Ordinary ingestion metering only.** Approve offline implementation and tests at each ordinary HTTP boundary including bootstrap, redirects, pagination, library retries and failures. Require persistent atomic logical and physical reservations before dispatch, explicit caps and host allowlists, zero automatic retries, cache accounting, concurrency and restart tests and a hard stop on unknown dispatch. Use fixtures only. Leave timers and providers off.
5. **Budgeted schedule only.** After metering proof, request approval specifying each provider, tickers, endpoints, session calendar, timezone, interval, start and expiry, per-run/day/month request and token or cost ceilings, timeout, missed-run policy and kill switch. Preview with `scripts.refresh_plan` and reconcile to actual remaining budgets before activation. Require single flight, no catch-up burst, stop on quota or uncertain dispatch. No implicit model or mail access.
6. **One manual n8n Gmail test only.** After verifying the actual inactive workflow and credential state, approve one named sender, one confirmed recipient shared with the API, one stored deterministic alert, one send attempt and one duplicate-suppression check. Disable redirects and send retries. Verify receipt and acknowledgment privately. Stop on ambiguous delivery. No schedule, model, external data retrieval or OAuth export.
