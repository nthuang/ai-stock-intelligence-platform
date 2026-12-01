# Research development handoff — December 1, 2026

## Current milestone — checkpoints 3–5 implemented; checkpoint 6 verification

Specialists now use the configured Groq model to select evidence, predicate-validated
interpretations, and one scoped follow-up tool. The server renders numerical facts and
explanations; synthesis organizes validated findings and preserves contrary observations.
News uses existing filtering/excerpts with shared per-physical-request accounting.
Current cached valuations are distinguished from explicit historical cutoffs.

Persistent LLM reservations, token accounting, observation-aware report caching,
cross-worker deduplication, PostgreSQL parallel evidence reads, cooperative deadlines,
and partial results are implemented without schema changes. Live generation is opt-in;
no SDK retries or nested legacy model-generation calls are reachable through this workflow.
The new private live `/research/analyze` endpoint and AI Research Terminal are integrated.
Offline fallback execution is clearly labeled, with a synthetic DEMO financial example.

Tests so far: focused existing workflow/news **80 passed**; initial new specialist/budget
suite **19 passed**. Final full suite against disposable PostgreSQL: **276 passed,
zero failed/skipped**, 61.11 seconds, two existing test-client deprecation warnings.
This includes migration, persistent budget, parallel collection, backtest and news-policy
regressions. The initial isolated PostgreSQL run had four existing timezone assertions
fail because initdb inherited Los Angeles time; configuring only the disposable databases
to UTC (matching the expected environment) resolved them. No application formula changed.
News policy evaluation: **60/60 cases, 16/16 guardrail checks; 0/13 unsupported probes
accepted**. Separate backtest-focused tests: **7 passed**. Python compilation, dependency
check and both Compose configuration checks passed.

Research Chromium browser test passed using the existing isolated browser installation.
Existing technical and fundamental Chromium checks and the offline HTTP smoke test also passed. The vulnerability audit checked 61 installed project packages, zero skipped, with no known vulnerabilities. Docker build was
attempted but the daemon returned HTTP 500 on `/_ping`; no image build or Docker smoke
success is claimed. The existing stock-review containers/volumes were not changed.

See [current architecture and API contract](agent-architecture.md). Relevant new modules:
`analysts.py`, `validation.py`, `synthesizer.py`, `provider.py`, `cache.py`; shared state,
workflow, tools and budgets were extended. Also changed: news guard/cache adapter,
access control, main API, dashboard, `.env.example`, Compose environment wiring, tests, smoke/browser scripts and CI.
No installed project dependency, migration, private configuration or backtest fixture changed.

### Local verification / startup

```bash
.venv/bin/python -m pytest tests/test_agents.py tests/test_agent_research.py -q
# Use ONLY a disposable database for this command:
TEST_DATABASE_URL=postgresql://USER@127.0.0.1:PORT/TEST_DB .venv/bin/python -m pytest -q
.venv/bin/python -m compileall -q backend scripts tests
.venv/bin/python -m pip check
.venv/bin/python -m scripts.evaluate_news --check --output /tmp/news-evaluation.json
# Start against an already migrated and seeded development database:
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
# Browser tools require an installed Playwright/Chromium outside project dependencies:
TEST_BASE_URL=http://127.0.0.1:8000 node scripts/check_research_dashboard.cjs
```

Live model use requires explicitly enabling `RESEARCH_LLM_ENABLED`, existing Groq
configuration, and `X-Research-Key`. No live calls were made during development.
Do not treat mocked model tests as evidence of real-model research accuracy.

### Exact continuation

Finish any unverified checkpoint-6 deployment checks after Docker is healthy: build,
isolated portfolio-demo HTTP/browser smoke, and hosted CI. Do not touch live volumes.
Then assess the finite interpretation catalog against carefully labeled provider examples;
expand predicates and concepts only with supporting data and adversarial validation tests.
Hard cancellation of running DB calls and broader open-ended business narratives remain
limitations. Do not replace the bounded model boundary with unconstrained prose generation.
Suggested commit: `feat: add grounded research specialists, budgets, cache and terminal`.

## Checkpoint 2 record — December 1, 2026

Implemented `backend/agents/{state,supervisor,tools,budgets,graph}.py` and package init,
plus focused tests in `tests/test_agents.py`. See [architecture and local invocation](agent-architecture.md).
The workflow is deterministic and read-only: typed state, conditional domain selection,
closed tools, shared cutoff, bounded history follow-ups, deduplication, atomic request
budgets, partial results, and serializable execution events. Existing `/ask` is unchanged.
LangGraph resolved without pin conflicts but proposed 20 extra packages; a small Python
workflow was selected for this bounded acyclic milestone. No packages were installed.

News is explicitly unavailable in this workflow until shared provider accounting exists.
Model-backed specialists and synthesized findings are not implemented. No new endpoint,
migration, dashboard, provider configuration, or Docker changes were introduced.
Resume at checkpoint 3 using the new contracts; checkpoints 3–6 remain outstanding.
Do not mistake cooperative deadline checks for interruption of running database reads.

Checkpoint-2 verification: **243 passed, 9 PostgreSQL checks skipped, zero failures**
in 78.44 seconds; two existing test-client deprecation warnings. The first focused run
passed 29 tests; the full run includes all 30 final agent-foundation cases. Compilation,
`pip check`, and `git diff --check` passed. Existing backtest reproducibility and news-policy
checks passed within the suite. PostgreSQL, Docker, browser, and live-provider checks were
not repeated; no schema, API, or UI changes require migration in this increment.

Next concrete work: add specialist findings and stable observation evidence IDs to the
existing state; validate financial values, units, companies, dates, and source references
before synthesis. Wrap the existing news/excerpt pipeline only when all nested calls can
be charged to a shared budget. Add model-backed interpretation using the configured Groq
model with deterministic fallback; do not advertise the present evidence collector as
completed analyst intelligence. Preserve the current tests and add evidence-injection,
unsupported-number, partial-domain, and conditional-follow-up cases before checkpoint 4.

Suggested commit: `feat: add bounded financial research workflow foundation`.

## Checkpoint 1 record

Checkpoint 1: deterministic routing foundation. No agent orchestration, new dependencies,
database schema changes, or comprehensive research endpoint has been introduced.

`POST /ask` recognizes stored technical, fundamental, price, and quantitative metrics.
Simple definitions bypass financial reports and all external providers. Explicit news
requests retain the existing grounded research path and citation/excerpt validation.
Unqualified comparison requests no longer trigger broad quantitative keyword matching.
The existing engines own every indicator and accounting calculation.

This increment adds up to four metrics per request, shared per-request report reuse,
combined structured components, fundamental source merging, and optional `period`
(`annual`, `quarterly`, `ttm`) and timezone-aware past `cutoff` fields. Natural-language
`as of YYYY-MM-DD` means end of that New York calendar day. Technical/fundamental
services enforce their existing historical semantics; price replay uses current stored
revisions and explicitly discloses that limitation. Quantitative cutoffs select the last
completed exchange session. “This week” counts exchange sessions from Monday through
the analysis session, anchored to the latest stored date when no cutoff is provided.
Stale stored data is labeled; this never silently refreshes a provider.

Examples:

- `Apple RSI and MACD as of 2026-01-02`
- `Microsoft revenue and free cash flow` with `period: annual`
- `Apple beta and volatility this week as of 2026-01-02`
- `Compare Nvidia and Microsoft's closing prices`
- `What does RSI and MACD measure?`

Unsupported/missing metrics and ambiguous moving-average families return clarification
or unavailable results. At most four companies are accepted for non-quantitative
numerical requests; existing bounded monitored-universe risk ranking remains supported.
Mixed SMA/EMA requests currently require separate questions. Supported metric aliases
are explicit; this is not a general natural-language parser. Historical news retrieval,
rich investment-thesis questions, and cross-domain analyst interpretation remain pending.
The dashboard has not yet been updated to render all structured financial contexts.

## Verification

Initial focused API/quantitative/research run: **77 passed**, two upstream test-client
deprecation warnings. Full suite and final focused verification results are recorded below.
All provider interactions in tests are mocked. Existing fixture-based backtest and news
policy tests are included in the full suite. No live-provider validation is claimed.
PostgreSQL integration checks require a disposable `TEST_DATABASE_URL`; no live database
migration was performed. Docker/browser verification was not repeated for this API-only
milestone. Prior November 30 fundamental verification remains a separate historical result.

Commands (from the repository root):

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest tests/test_api.py tests/test_quantitative.py tests/test_research.py -q
.venv/bin/python -m compileall -q backend
.venv/bin/python -m pip check
# Start only against an already configured, migrated development database:
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

No new environment variables are required. Existing database/provider configuration
still applies to the original news research path.

## Checkpoint 1 continuation (superseded by checkpoint 2 above)

Begin checkpoint 2 by reading this handoff, `backend/question_routing.py`, the `/ask`
handler, schemas, and existing evidence/cache services. Preserve the deterministic
bypass and its tests. Implement validated research state, a read-only typed tool registry,
a deterministic supervisor, and bounded orchestration. Verify dependency compatibility
before choosing LangGraph; a small Python orchestrator is acceptable if justified.
Do not represent tool execution as LLM-generated analysis.

Remaining checkpoints:

2. Typed state, tools, supervisor, basic conditional orchestration.
3. Technical/fundamental/news/risk analysts and synthesis with validated financial evidence
   IDs, units, dates, numerical claims, and existing exact news excerpts.
4. Persistent concurrency-safe LLM reservations, shared request budgets, deduplication,
   observation-aware caches, deadlines, bounded recovery, and partial failures.
5. Comprehensive research API and dashboard; expose real statuses and financial contexts.
6. Clearly labeled offline workflow cases, isolated PostgreSQL/migration checks, Docker and
   browser verification, CI, and complete architecture documentation.

Keep specialist execution conditional, reuse the configured Groq model, and count nested
provider calls against shared budgets. Current news budgets are not a substitute for the
pending shared agent/LLM limits. No claims of improved model accuracy have been established.
Do not migrate the live database, modify private `.env`, send Gmail, or commit/deploy.

Final checkpoint-1 full suite: **213 passed, 9 skipped, 0 failed** in 89.51 seconds;
two upstream test-client deprecation warnings. The nine skips are PostgreSQL integration
checks without `TEST_DATABASE_URL`. The first full run exposed a cross-year weekly-session
counting error (212 passed, 1 failed, 9 skipped); it was corrected and the full rerun passed.
Backtest fixture reproducibility and news-policy regression tests passed within this suite.
Python compilation, `pip check`, and `git diff --check` passed. No Docker/browser or isolated
PostgreSQL rerun was performed in this checkpoint. No live records or private configuration
were changed. Current modified files: `backend/question_routing.py`, `backend/schemas.py`,
`tests/test_api.py`, `README.MD`, and this handoff.
