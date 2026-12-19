# Offline demonstration deployment plan

No hosted service, paid infrastructure or public deployment was created. Local
Docker runtime and fictional content acceptance now passed; see
[December 11 verification](fictional-public-demo.md). Public data is independently
generated, with three fictional equities and two fictional benchmarks. Existing
historical regression CSVs remain separate and unchanged. This demonstration must
not be described as validated real-company financial research.

Use the existing Docker/Compose architecture on a single Linux host. Start with
a provisional 2 vCPU/4 GiB memory budget and persistent storage sized from actual
DB/backups; this is a planning allowance, not a measured minimum. Optional local
models need additional memory/headroom, explicitly provisioned assets and the
hash-locked optional inference image. They are unnecessary for fixture demo use.
Choose a host only after measuring the built images and representative load.

## Rebuild the existing fictional demo

The December 11 project `market-fictional-20261211` is the dedicated fictional
environment. From the repository root with Docker Desktop running and port
18002 available, use the same project name and both Compose files.

```powershell
docker compose -p market-fictional-20261211 --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml config --quiet
docker compose -p market-fictional-20261211 --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml up --build -d --wait api
docker compose -p market-fictional-20261211 --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml ps
```

Open [Market Observatory](http://127.0.0.1:18002/dashboard#overview). The
migrate and ingest dependencies operate only on this Compose project's database.
A repeat ingest verifies the fictional marker. Stop if the marker fails. Keep
the volume intact and inspect the project name. Never point these commands at
a private database or reuse a private volume. Stop this demo without deleting
its data with `docker compose -p market-fictional-20261211 --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml stop`.

See the [dashboard guide](dashboard.md) for workflows and the
[verification notes](fictional-public-demo.md) for local smoke and browser checks.

## Isolated build and initialization

Use a NEW project name and dedicated database volume/network. Never mount private
stock-review/n8n volumes or supply private DB/provider credentials. Inspect merged
configuration before starting; use `.env.example`, never the private .env:

```bash
docker compose -p market-public-rehearsal --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml config --quiet
docker compose -p market-public-rehearsal --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml build api
docker compose -p market-public-rehearsal --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml up -d --wait api
python -m scripts.smoke_test --base-url http://127.0.0.1:18002
docker compose -p market-public-rehearsal --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml images
```

These runtime commands were verified with a new isolated project on December 11.
For each release, record image IDs/sizes,
wall time to healthy, `docker stats --no-stream`, HTTP/browser results and all
optional-feature unavailable states before approving hosting. Reuse the eight
browser harnesses with TEST_BASE_URL and NODE_PATH; allow rate windows between
public harnesses as CI does. The isolated native helper covers these workflows
but does not substitute for container verification.

Explicit migrate/ingest one-shot dependencies initialize this **new demo** DB;
API startup only verifies schemas. Preserve application revisions 1–4. Private
checkpoint access is disabled in public mode. Test optional RAG and sentiment
overlays separately with read-only asset paths and explicit schema/model setup,
following financial-rag.md and financial-sentiment.md. Missing optional assets
must not trigger downloads or provider fallback. Do not add those overlays to
the first public fixture deployment without a demonstrated need.

## Hosting controls

Keep DATA_MODE=demo, DEPLOYMENT_MODE=public_demo; omit all provider, portfolio,
notification and private research keys. Do not connect the public service to a
personal DB. The health endpoint checks DB reachability/data state; HTTP success
does not prove fresh/live financial acceptance. Inspect status/degraded fields.

Terminate HTTPS at an existing reverse proxy, forward only the API port on an
internal network and keep DB ports private. Preserve SSE buffering-off and long
enough read timeouts. Trust forwarding headers only from the configured proxy;
do not trust arbitrary X-Forwarded-For clients. App demo quotas are per process:
30 requests/client/minute and 600 total/minute. Behind an untrusted proxy all
clients intentionally share its address. Add proxy body/time/concurrency limits
and confirm static/dashboard loading under those limits; do not blindly increase
quotas. Keep one API worker unless aggregate quota behavior is separately reviewed.

No restart policy is currently configured by Compose: the operator must explicitly
choose/test `unless-stopped` or host service supervision for long-lived services,
leaving migration/ingestion one-shots unsupervised. Test crash/restart recovery
before claiming operational reliability. Keep structured logs free of request
bodies, tokens, DSNs and private ledger data; configure retention/rotation and
observe health/errors/resource use. Do not enable external tracing for private data.

Back up the demo database/configuration and retain a reproducible fixture seed.
Private deployments additionally require verified DB and n8n encrypted-credential
backups, restricted network access and the operator-controlled upgrade procedure.
Rollback switches to a matched previous image/database pair; never delete volumes.

## Git and hosted CI

The current Git tree was clean before this release cycle; completed feature work
was already recorded in history. Do not rewrite it. Suggested new commits after
review: (1) legacy live authorization plus dashboard/n8n callers and regression
tests; (2) review exports/benchmark tooling and artifacts; (3) operational runbooks
and presentation. Inspect before staging:

```bash
git status --short
git diff --check
git diff -- backend/access.py tests/test_access.py tests/test_api.py automation/n8n_workflow.json
git add -p
git diff --cached --stat
# Commit/push only when explicitly chosen by the operator.
```

After an authorized push/PR, inspect Actions in GitHub or use:

```bash
gh run list --workflow ci.yml --limit 5
gh run view RUN_ID
gh run view RUN_ID --log-failed
```

No hosted run was triggered/observed here. CI already defines locks, PG/pgvector,
migrations, tests, Docker/smoke, browsers/recovery, backtest/news, real optional
models, retrieval integrity and dependency audit. Human relevance acceptance
remains a separate deliberate `evaluate_filings_v2 --check` gate, never inferred
from engineering CI success. Before hosting, record the actual run URL/revision
and inspect artifacts and each job; no skipped failing checks count as acceptance.
