# Operations and operator-controlled upgrade

December 11: the existing procedure passed synthetic rehearsal against new Docker
PostgreSQL 17.10/pgvector 0.8.2 infrastructure, including complete dump/restore and
identity/vector preservation. Artifact: `fictional_docker_pgvector_restore.json`.
No actual private backup was provided or used. Public initialization now refuses
existing populated volumes; it is not an upgrade/sanitization path for private data.
Use the private procedure below only after separately approving its target.

No existing stock-review configuration, database, credentials or volumes were
inspected or modified. The following live procedure is prepared, not executed.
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
HTML/source links and completion record, repeat once to confirm suppression, then
activate the reviewed schedule. No email/OAuth/schedule changes occurred this cycle.
