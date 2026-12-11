# Release readiness — December 10, 2026

This is a targeted operational review of the completed application. Engineering
verification does not establish live-provider accuracy or independent evaluation.

| Category | Actual status |
| --- | --- |
| Implementation complete | Four-agent terminal and eight workspaces; forward application revisions 1–4, checkpoint revision 2 |
| Locally verified | Current 520 tests passed, zero failures/skips (84.58s, one upstream warning); native PG17/pgvector, real models, eight browsers/SSE and restore checks |
| Live verified | None in this cycle; separate approval required for each provider |
| Human acceptance pending | 287 filing judgments and 17 sentiment cases; frozen split/content/grades untouched |
| Environment blocked | Docker Desktop distribution stopped, default engine pipe missing; image sizes/startup/runtime not measured |
| Hosted deployment verified | None; no push, hosted CI run or deployment performed |

Confirmed fix: legacy live `/ask`, `/stock-news` and `/ai-summary/latest` were
outside the private research gate and could consume provider resources without
the research key. They now share X-Research-Key authorization, including existing
notification-key fallback, before route work. Dashboard callers and inactive n8n
workflow were updated. Invalid credentials are tested before refresh executes.
Provider-free legacy `/ask` requests are also gated in live mode for consistency.

Reviewed controls: portfolio key/owner scope and public-demo denial; checkpoint
lookup/resume key gates; persistent provider attempt budgets; bounded typed inputs,
parameterized values/validated SQL identifiers; exact filing citations and limited
news interpretation; escaped notification HTML; separate schemas and explicit
migrations; no implicit model download or DDL at startup; two-slot SSE/retrieval
bounds and sanitized database errors. This is a targeted source/test review, not
a penetration test or comprehensive security certification.

The current locked-profile audit is `data/processed/release_dependency_audit.json`.
Zero known vulnerabilities does not establish security acceptance. The supported
meteorjson transition and saver DDL fingerprint remain unchanged; monitor the
documented May 31, 2027 upstream support horizon and re-audit before release.

Public hosting requires a dedicated fictional-only seeded database and a separate
deployment with no private credentials or reachable private database. Demo mode
alone is not data sanitization: never reuse the personal database. Local private
mode is a trusted-network application, not general multi-tenant authentication.

Content gate: existing market CSV fixtures use real ticker names and are displayed
as historical demo snapshots, while DEMO filings/sentiment/portfolio are fictional.
The current demo must not be described as entirely fictional-only. Reconcile this
with the requested fictional-only public-release scope before hosting; the current
isolated verification does not certify that content requirement.

Read [operations/upgrade](operations.md), [deployment](deployment.md),
[provider approval matrix](live-provider-validation.md), [measurements](performance-benchmarks.md)
and the latest [handoff](research-development-handoff.md) before release.

Engineering acceptance: full tests, native migrations/restore, model integrity,
retrieval integrity, protected backtest, news policy, all browsers, dependency and
Compose checks. Release acceptance additionally needs human review, approved real
issuer/provider tests, actual Docker runtime and observed hosted CI. Do not weaken
the filing evaluator's `--check` gate to obtain a green release.
