# Operations and operator-controlled upgrade

**Current private installation** — [open the stored dashboard](http://127.0.0.1:18001/dashboard) or use the [two-service operating guide](../deploy/private/README.md). Start Docker Desktop manually. The older migration and infrastructure planning sections are historical for this installation. Keep stock-review stopped.

December 11: the existing procedure passed synthetic rehearsal against new Docker
PostgreSQL 17.10/pgvector 0.8.2 infrastructure, including complete dump/restore and
identity/vector preservation. Artifact: `fictional_docker_pgvector_restore.json`.
No actual private backup was provided or used. Public initialization now refuses
existing populated volumes; it is not an upgrade/sanitization path for private data.
Use the private procedure below only after separately approving its target.

The December 11 rehearsal used synthetic data. The December 29 read-only
inventory found a stopped PG17 source with a residual PID file. Follow the
[cold backup and isolated recovery plan](research-development-handoff.md#next-approval-and-isolated-rehearsal-plan)
before using any logical backup commands on a recovered copy.
Use a maintenance window and separately approve the exact target before any live
mutation. Keep n8n schedules inactive during rehearsal and cutover.

## Preflight and backups

Use a PostgreSQL service file/PGPASSFILE with restrictive filesystem permissions;
do not put passwords in command lines, terminal output or Git. Configure local
service aliases `stock_review_source` (existing DB) and `stock_review_rehearsal`
(new disposable DB). Record image digests/code revision and rendered Compose
configuration privately; rendered configuration may contain secrets. Do not paste it.

Read-only preflight, after selecting the intended service:

```bash
psql service=stock_review_source -X -v ON_ERROR_STOP=1 -c 'SHOW server_version'
psql service=stock_review_source -X -v ON_ERROR_STOP=1 -c 'SELECT extname, extversion FROM pg_extension ORDER BY extname'
psql service=stock_review_source -X -v ON_ERROR_STOP=1 -c "SELECT schemaname, tablename FROM pg_tables WHERE tablename IN ('schema_revisions','research_schema_revision') ORDER BY 1,2"
psql service=stock_review_source -X -v ON_ERROR_STOP=1 -c 'TABLE public.schema_revisions'
# Substitute the operator-confirmed checkpoint schema; do not assume it exists.
psql service=stock_review_source -X -v ON_ERROR_STOP=1 -c 'TABLE research_graph.research_schema_revision'
```

Missing ledgers are a finding, not permission to stamp them. Confirm application
schema/search_path and existing table shapes; the migration refuses unknown drift.
Confirm PG17 compatibility, pgvector 0.8.2 binaries and all extension dependencies.
No automatic shared-extension upgrade is permitted.

Create a restricted backup directory outside Git. Use matching PostgreSQL clients:

```bash
umask 077
mkdir -p "$HOME/market-upgrade-backup"
pg_dump --dbname=service=stock_review_source --format=custom --file="$HOME/market-upgrade-backup/app.dump"
pg_restore --list "$HOME/market-upgrade-backup/app.dump" > "$HOME/market-upgrade-backup/app.contents"
sha256sum "$HOME/market-upgrade-backup/app.dump" > "$HOME/market-upgrade-backup/app.dump.sha256"
sha256sum --check "$HOME/market-upgrade-backup/app.dump.sha256"
```

An archive listing/hash alone is not a restore test. Separately back up role/grant
definitions securely if required. Preserve n8n's **existing** encryption key and
credential/workflow database together, using its storage-specific consistent
backup procedure while stopped. Do not rotate its encryption key, export decrypted
credentials, mount a new empty directory over its volume or use `down -v`.

## Disposable rehearsal, then separately approved live cutover

Provision a new empty disposable database using a privileged operator connection;
never restore over the source. Ensure extension binaries are installed first.

```bash
pg_restore --dbname=service=stock_review_rehearsal --exit-on-error --no-owner "$HOME/market-upgrade-backup/app.dump"
```

Confirm source/rehearsal row counts, known record IDs, ledger revisions, checkpoint
counts, source hashes and private transaction accounting before upgrading. Keep
these records private. Set an explicit runtime DATABASE_URL via the secret manager
for the rehearsal database, and disable private .env loading/providers:

```bash
export PYTHON_DOTENV_DISABLED=1 DATA_MODE=demo RESEARCH_LLM_ENABLED=false NEWS_ENABLED=false PORTFOLIO_LLM_ENABLED=false
# DATABASE_URL must already select the new rehearsal database, never the source.
python -m backend.migrations
python -m backend.checkpoint_migrations
# Optional corpus/index setup only after separate schema/extension review:
python -m scripts.setup_filing_schemas --database-url-env DATABASE_URL
```

Application upgrade verifies revisions 1–4; checkpoint revision 2 accepts only the
reviewed prior ledger and preserves old checkpoints. Do not seed fictional data
into a restored personal database. Optional assets are provisioned explicitly;
missing assets must report unavailable without downloading. Checkpoint schema
revision and optional corpus/index ledgers are independent of the app ledger.

Post-upgrade: compare counts/IDs/hashes and FIFO balances, `require_current`,
health, unauthorized 403 responses, stored analyses and owned checkpoint recovery.
Use known safe stored records; no provider-enabled API startup without its approval.
Take a second dump and restore it to another disposable DB for final confirmation.
Native automated rehearsal command on the isolated test cluster:

```bash
PYTHON_DOTENV_DISABLED=1 python -m scripts.check_filing_database --pg-bin /tmp/market-sentiment-pg17/bin --output /tmp/release-db.json
```

This synthetic check is not rehearsal of your actual private backup. Once approved,
repeat the same reviewed migration commands with the **explicitly confirmed live**
DATABASE_URL, after stopping writers and taking a fresh verified backup. No command
in this document grants that approval. Never use ordinary Compose `up` as a live
preflight: its migrate/ingest dependencies perform writes and may contact providers.

Rollback is restore-and-switch to a separate database plus the prior matching
image/configuration. No destructive down migration exists. Old code can reject
new ledgers, so reverting only code is not sufficient. Preserve the original DB,
backup and volumes until acceptance; account for writes since the backup.

## n8n and Gmail

Import `automation/n8n_workflow.json` as a **new inactive** workflow in the existing
editor; do not replace active workflow data or credentials. Set the internal API
URL (`http://api:8000` on Compose), configure RESEARCH_API_KEY or existing
NOTIFICATION_API_KEY fallback, and the separate X-Notification-Key claim/complete
headers. Configure ALERT_EMAIL privately. Authenticate Gmail OAuth in n8n with
the intended sender and verified redirect URI; preserve encrypted credentials.

Inspect the 18:00 America/New_York schedule before activation. The workflow checks
signals, claims a date/recipient lease, sends escaped API HTML, then acknowledges.
The ten-minute lease reduces duplicates but is **not exactly-once email delivery**:
a send accepted by Gmail followed by a failed acknowledgment can be duplicated
on retry. Inspect executions and sent mail before retrying ambiguous failures.

First test with Gmail disconnected/disabled and fixture API output. After separate
explicit permission, perform one manual delivery to the approved recipient, inspect
HTML/source links and completion record, check suppression without sending a second message. Activation requires
a later, separate decision. No email/OAuth/schedule changes occurred this cycle.

## December 28 operating procedure

The following supersedes the earlier Gmail activation wording. The earlier example uses demo mode only in an isolated process for migrations. Never start the demo ingester or ordinary live API on a personal restore. Use DATA_MODE=stored, PYTHON_DOTENV_DISABLED=1, DEPLOYMENT_MODE=local and all provider flags off for read-only checks. No hosted job or scheduler has been registered.

### Refresh plan

Run `python -m scripts.refresh_plan` for a local preview. Every entry is disabled and missing budgets fail closed. The preview does not launch jobs. These are proposed maximums for the three-company pilot universe plus two benchmarks. Recompute caps and approve per provider before any activation.

| Offset from actual NASDAQ close | Work | Batch ceiling, logical / HTTP |
| --- | --- | --- |
| +15 minutes | Incremental market sessions, bounded revision overlap, validate complete sessions and actions | 5 / 12 |
| +30 | Refresh missing or expiring equity snapshots after market validation | 3 / 5 |
| +60 | Check SEC submissions once per trading day. Refresh companyfacts only on change or weekly expiry. Reuse ticker mapping | 7 / 7 |
| +75 | Eligible new primary filings only, one per issuer, index locally after exact hashing and pin verification | 3 / 3 |
| +90 | One bounded news search and one RSS feed per issuer, deduplicate canonical URL and content hash | 6 / 6 |
| +105 | Pinned local sentiment on new eligible IDs and changed model versions only | 0 / 0 |
| +110 | Optional separately approved cached four-domain summary, only when evidence passes | 5 / 5 |

Use New York exchange dates and actual early closes. Skip non-sessions. A missing session requires a reviewed catch-up plan before advancing the watermark. On closed days keep last-known data marked with cache and session age. Calendar gating belongs in the worker even if triggered by n8n. Do not run concurrent periodic scripts and API refreshes. Ordinary yfinance, SEC and legacy summary clients do not all enforce these physical caps today. Enabling the preview or an ordinary live stack is not an approved deployment path.

For implementation, retain existing provider caches, single-flight advisory locks, durable ExecutionJournal reservations and unique observation IDs. Key work by session, provider, issuer, purpose and methodology. Reserve each logical operation and each physical attempt including cookies/crumbs before dispatch. Use the smaller of remaining batch and provider allowances. Share SEC counts across facts and filings, respect pacing and cooldowns. Respect snapshot cap 20/day, configured news daily/monthly quotas and model daily/monthly quotas. No retries or redirects by default. Validate timestamps, currency, completeness and exact filing or article identity before atomic publication. Commit counters independently of results. Recover completed keys from storage. Quarantine any reserved request without a definitive outcome for manual review. Record status, missing IDs, durations and last successful session without secrets. A failed source retains prior observations and warnings and blocks dependent summaries. Exercise every adapter with mocked failure, restart and overlap before enabling any provider.

### Cached interest approval boundary

**Completed December 29, 2026. Do not replay the write.** The [handoff](research-development-handoff.md#cached-interest-backfill-completed) records the recovery and backup digests. The private manifest `$ROOT/interest-20261228.private.json` contains 28 MSFT and 34 NVDA observations, exactly one tag InterestExpenseNonoperating under us-gaap, concept nonoperating_interest_expense, positive USD only. No replacement of InterestExpense, no new filings, no other records, and no SIC 6000–6999 issuer. The sorted ID array digest using financial_data.digest is `a36cf9bd2400e265133514c2b2bf8e349f6c4c40c18a65c22c02d2ba3f1777d2`.

Verify archives offline in Ubuntu. Use the replacement checksum record because the original sidecar is empty. The optional SQL check requires an already running pilot. It does not start a server.

```bash
set -eu
export ROOT="$HOME/.local/share/market-observatory/pilot-20261218"
export LD_LIBRARY_PATH="$ROOT/pg17/lib" PATH="$ROOT/pg17/bin:$PATH"
(cd "$ROOT/interest-20261229-0644" &&
  sha256sum -c revalidated.sha256 after.dump.sha256 cluster-before-start.sha256 &&
  pg_restore -f /dev/null after.dump)
if pg_ctl -D "$ROOT/data" status >/dev/null; then
  PGOPTIONS='-c default_transaction_read_only=on' psql -XAt -v ON_ERROR_STOP=1 \
    -h "$ROOT/socket" -p 55491 -d market_pilot_20261218_recovery \
    -c 'select current_database(), current_setting($$transaction_read_only$$), count(*), count(distinct id) from public.financial_observations'
fi
```

Expect `market_pilot_20261218_recovery|on|10164|10164` if running. Stop on mismatch. The original 10,102 records and all provider caches matched the backup. The guarded insert returned 62 rows and the second pass returned zero. The post-write restore was verified separately. Preserve both archives and both verification databases. Never restore over an original database.

### Private inventory and cutover gates

The [equity rehearsal](private-cutover-proposal.md#equity-rehearsal-completed) passed on a fresh SEC restore. Follow the [production checklist](private-cutover-proposal.md#production-readiness-checklist). No production transfer is approved. Preserve all 620 missing observation times and the NVDA warning.

Use `market_mode=retrospective` for revised session history. Use `market_mode=strict` with an aware UTC cutoff for observation-time filtering. A strict price requires a completed session and a recorded timestamp between its close and the cutoff, inclusive. Missing versions stay unavailable. This does not reconstruct a historical feed, watchlist membership or the ledger as entered at that time. Current-only alerts are separate. Technical and risk calculations use eligible prices at query time. Read through the application because legacy database indicator columns remain unchanged or null. Keep SPY and QQQ out of coverage until a separately approved refresh verifies them.

The [December 29 isolated rehearsal](research-development-handoff.md#private-rehearsal-status) found an unversioned private source missing two baseline tables. Direct application upgrade refuses that state. Follow the [review and rollback proposal](private-cutover-proposal.md) before any production decision. The CLI examples below do not perform the required preparation.

The [December 29 offline inventory](research-development-handoff.md#december-29-private-docker-inventory) found four stopped stock-review containers, PG17 and n8n SQLite volumes, and no migrate container. API and ingest have live provider settings. Do not start Docker services for discovery. The commands below are reference checks for a separately controlled environment. Confirm the selected database is safe and running before any SQL. Use read-only transactions.

```bash
docker compose ls -a
docker ps -a --filter label=com.docker.compose.project=stock-review --format '{{.Names}} {{.Image}} {{.Status}}'
docker volume ls --filter label=com.docker.compose.project=stock-review
docker compose -p stock-review --profile automation config --services
docker compose -p stock-review --profile automation config --volumes
psql service=stock_review_source -XAtc "select schemaname,tablename from pg_tables where schemaname not in ('pg_catalog','information_schema') order by 1,2"
```

Check actual mounts and image IDs with restricted inspect templates. Do not display the full environment. Inventory app revisions 1 baseline, 2 financial, 3 news and sentiment, 4 portfolios, checkpoint revision 2 in the actual separate schema, and optional filing ledgers. Verify owner IDs, portfolio transaction IDs, idempotency keys, timestamps, FIFO cost, cash, holdings and private authorization. Preserve n8n workflow IDs, active states, timezone, credential references, encryption key and consistent backing store as one restricted backup. Do not export OAuth tokens. Base postgres:17 alone does not ensure vector binaries. Use a separately provisioned compatible PG17/vector 0.8.2 target, never mount upgraded binaries over the private volume. Replace example passwords via managed secrets before release.

Apply the preflight, custom dump, checksum and separate restoration instructions above. Stop writers first, including n8n and periodic jobs, without deleting volumes. On the candidate check identity before setting DATABASE_URL, migrate and verify twice, compare counts, ownership and sample calculations, test checkpoint replay with owned unexpired fixtures, unauthorized denial, and dump/restore the result again. No private data belongs on the public deployment. After explicit cutover approval, freeze writes again, reconcile any delta from the rehearsal backup, repeat on a fresh candidate and switch only the private application connection and reviewed image. Verify health, stale data, FIFO, roles and UI before re-enabling writes. Leave ingest and automation off. Roll back by stopping candidate writers, preserving post-switch deltas, restoring the original image/config and pointing at the untouched frozen source or a verified separate restore. Reconcile intervening writes before reopening. No down migrations or destructive volume commands.

For data reconciliation, stage only selected public observations in a separate namespace. Match listing, ticker, currency, session, basis, cutoff, provider revision, SEC accession and tag, filing hashes, news hashes and sentiment model version. Require explicit review for collisions. Append only approved missing rows and regenerate dependent indexes locally. Never import pilot identities, portfolio records, execution IDs, watchlists, provider budgets, service credentials, caches or delivery leases over the private versions.

### Manual mail test and later activation

1. Import the JSON as a new inactive copy after approval. Keep schedules and Gmail disconnected during fixture review. Verify environment access is restricted to trusted operators. Set one exact ALERT_EMAIL on API and n8n, the same notification secret on both and a separate research key. Review the existing OAuth reference privately.
2. Allow only GET http://api:8000/ai-summary/latest?eligibility_only=true with X-Research-Key, then POST /notifications/claim and /notifications/complete on the same origin with X-Notification-Key. No redirects. Check the imported HTTP options, timezone America/New_York and the 18:00 trigger. The eligibility query skips research generation. Stale, provisional, wrong-session or no-signal data cannot deliver. The claim uses stored calculations, session, price observations and benchmark context. A separate model summary would require its own budget.
3. For a separately authorized Gmail test, use a genuine eligible closed session, inspect recipient, escaped HTML and freshness, bind the existing OAuth credential, then manually execute once. Verify one sent item, one received item and recorded acknowledgment. Repeat only the eligibility and claim steps to confirm already_sent. Never override the gate to force delivery.
4. Keep Gmail retries disabled. Only the idempotent acknowledgment retries. The ten-minute lease can expire after an ambiguous send. On a failed node stop the workflow, note the failing node/status privately, inspect Sent and delivery state and reconcile before any manual retry. Do not send errors by email or persist full payloads. Failure reporting is through the failed execution and operator checks. No exactly-once guarantee.
5. Activation is a separate approval after healthy refresh jobs, measured budgets, secret review and successful duplicate checks. Enable one reviewed workflow, observe the first close and disable on any unexpected dispatch or stale evidence.
