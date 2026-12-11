# Financial research architecture — LangGraph

December 10 technical/screening extension: the four specialists remain unchanged.
The Technical specialist additionally owns `technical_structure`, `technical_patterns`,
`technical_volume`, `technical_volatility` and `technical_breakouts` StructuredTools.
These share one request-local deterministic report, alongside summary/history, with
the same company allowlist, cutoff, tool/provider budgets and cache rules. Pivot
observation and confirmation are distinct dates. Only confirmed allowlisted patterns,
closed candles/events and confirmed-pivot relations within the cutoff become eligible
evidence. Finite predicates permit descriptive interpretations, never invented values,
confirmation dates, future prices or success probabilities. Evidence version is now
`technical-structure-evidence-v3`, invalidating prior report caches. Model context favors
the latest meaningful metrics plus bounded earlier observations; raw history stays in
the tool result. Fictional technical/risk research requires DEMO alone and explicit
`technical_demo:true`; provenance stays synthetic throughout tool results and evidence.

Screening is a direct deterministic service and `/ask` route, not a fifth specialist.
Request-owned allowlisted filters resolve a bounded stored universe and reuse financial,
technical and risk services. Ambiguous phrases never generate model-owned thresholds.
Research transfer selects explicit companies/domains and requires terminal submission;
embedded screen filters are rejected by ResearchRequest so they cannot be ignored or
silently broadened. No screening provider calls, new queues or schema migrations.
See [screening contracts and historical limits](stock-screening.md) and
[technical formulas and confirmation rules](technical-analysis.md).

December 10 filing integration: `backend/filings` services support immutable documents,
pinned local embeddings and scoped PostgreSQL hybrid retrieval. Fundamental alone owns
filing_search/list/section/compare StructuredTools. Qualitative requests pin the original
corpus/model/parameters before graph execution, including pre-validation durable state.
Cache keys include that identity; recovery validates original evidence and returns a bounded
partial result if unavailable, never silently replacing it. Filing findings permit exact
attributed quotes and generic valuation context, not unrestricted qualitative claims or
inferred numerical forecasts. Exact source matching is not semantic entailment. Local
retrieval has two process-wide slots and shares request tool/deadline/duplicate limits.
Sanitized filing SSE events expose status/counts. The same four-agent workflow remains active.
See [financial RAG implementation](financial-rag.md) for measured provisional results.

The production execution path is `backend/agents/graph.py`, a compiled LangGraph
StateGraph. Financial calculations remain in the existing technical, fundamental,
quantitative and question-routing modules. The old orchestration description is a
[superseded historical record](custom-agent-architecture.md); the only executable
custom runner is a temporary parity reference under `tests/reference/`.

```mermaid
flowchart TD
    START --> validate_request --> supervisor
    supervisor -->|simple question| direct --> final_report
    supervisor -->|ambiguous request| clarification --> final_report
    supervisor -->|selected domains only| Evidence
    subgraph Evidence[Evidence collection: PostgreSQL fan-out; SQLite plan order]
      technical_evidence
      fundamental_evidence
      risk_evidence
      news_evidence
    end
    Evidence --> cache_lookup
    cache_lookup -->|hit, busy or error| final_report
    cache_lookup -->|miss| Analysts
    subgraph Analysts[Selected specialists in plan order]
      model_and_validate -->|one authorized follow-up| follow_up_tool
      follow_up_tool -->|one additional model turn| model_and_validate
      model_and_validate --> finish_specialist
    end
    Analysts --> synthesis --> final_report --> END
```

The root has separate evidence and analyst nodes for each domain. Keyed reducers merge
`collected` results and `collection_events`; each parallel branch owns one domain.
PostgreSQL evidence reads run concurrently, up to four branches. SQLite executes in
plan order to preserve deterministic tight-budget behavior. Analysts execute sequentially
to share six model-attempt reservations predictably. Each specialist runs its own compiled
subgraph with at most one follow-up. Root recursion is bounded at 32; specialist recursion
at 8. No multi-agent framework performs financial calculations.

## LangChain boundary and evidence validation

Scoped `StructuredTool` objects expose only the selected domain's approved financial
reads and monitored companies. Pydantic rejects unexpected arguments. Tool execution
always passes through the existing registry, request budgets and duplicate-read cache.

`ChatPromptTemplate` formats inputs; `ChatGroq` invokes the configured `GROQ_MODEL`
with temperature zero, JSON-object response mode, bounded input/output and timeout,
and `max_retries=0`. `JsonOutputParser` parses the result. Native strict JSON-schema or
provider tool calling is not assumed. There is no capability probe, hidden retry or
automatic repair request. No live Groq compatibility/quality claim follows from mocked tests.

Model output and application validation share a graph node: unsupported raw prose never
becomes checkpoint state. Models select stable evidence IDs and finite interpretations;
predicates check the actual numerical evidence. The server renders financial facts,
periods, units and provenance. News requires an exact eligible source excerpt. Synthesis
may order validated findings, but cannot invent claims or suppress contrary evidence.
Simple numerical and educational answers retain provider-free deterministic routing.

## Accounting, caching and recovery

Per-request tool/model/news/step limits and cooperative deadlines are shared by all nodes.
Daily/monthly research LLM reservations and reported token totals use the existing
`NewsUsage` ledger. News also retains its existing persistent search quota; each physical
Tavily/RSS request passes the research request guard. **Legacy `/ask` and daily summary
Groq requests do not share the research LLM ledger.** Their existing limits remain
separate; the research workflow never invokes their nested model-generation paths.

Report cache identity includes source observations, financial periods, cutoff semantics,
configuration and methodology. PostgreSQL advisory locks deduplicate equivalent model
research across workers. Cached reports preserve current request identity and usage.

Optional `PostgresSaver` persistence uses a dedicated schema, strict JSON/msgpack allowed
modules and no pickle fallback. Runtime resources (engines, connections, clients, locks,
cancellation flags) live in `ExecutionContext`, not graph state. Stored state contains the
user's research question, financial evidence and validated findings; protect it as private
application data. Do not place credentials in questions. Execution elapsed time is measured per invocation (resume downtime is included in the
original deadline, not active execution duration). Private model reasoning is neither
requested nor stored. Automatic LangSmith export is disabled even if a legacy tracing
variable is set.

Execution UUIDs are server generated. Resume uses the saved methodology, cutoff, original
acceptance time and request limits. The original deadline includes downtime; resuming an
old run can therefore produce only a partial/fallback result. Completed resume returns the
persisted final report without executing providers. Missing, expired or incompatible
sessions fail closed. PostgreSQL advisory locks prevent simultaneous execution/resume of
the same ID across workers; equivalent cache work has its own lock.

`ExecutionJournal` commits a stable provider-attempt slot **before** physical I/O. If a
process fails after reservation, recovery will not repeat that slot, even if it cannot tell
whether the request reached the provider. Results or token usage may be lost in that
window; missing results become explicit fallbacks. This is conservative at-most-once
attempt replay, **not exactly-once external execution**. Persistent daily/monthly charges
are not refunded. Deterministic reads may repeat after a crash and consume the remaining
original budget. No provider call is permitted when reservation storage fails.

## Explicit schema setup and retention

No API startup path runs checkpoint migrations. With an operator-selected disposable or
approved database URL, run:

```bash
export PYTHON_DOTENV_DISABLED=1
export DATABASE_URL='postgresql://USER@127.0.0.1:PORT/APP_DATABASE'
export RESEARCH_CHECKPOINT_SCHEMA=research_graph
.venv/bin/python -m backend.checkpoint_migrations
export RESEARCH_CHECKPOINTS_ENABLED=true
```

The versioned setup wraps pinned `langgraph-checkpoint-postgres==3.2.1` setup in the
dedicated schema and verifies its revision. It rejects unversioned nonempty schemas and
incompatible revisions. Application migrations and financial tables are separate. Do not
point this command at a live database without operator approval.

`RESEARCH_CHECKPOINT_RETENTION_DAYS` defaults to 7, clamped to 1–30. It limits resume
access from the original start. Physical cleanup is explicit and bounded:

```bash
.venv/bin/python -m backend.agents.retention --limit 100          # dry run
.venv/bin/python -m backend.agents.retention --limit 100 --apply  # approved DB only
```

Cleanup selects at most 100 executions by default (maximum 1000) whose most recent
checkpoint predates retention. A recent write conservatively delays deletion beyond the
resume window. It skips executing threads. In one transaction it removes only their
checkpoint blobs/writes/state and compacts their execution journals into minimal retired-ID
and usage tombstones. Tombstones are retained indefinitely to prevent ID reuse; daily and
monthly provider accounting is untouched. Never sweep these journal rows by generic cache
expiry. No automatic background cleanup or live cleanup is configured.

## API, SSE and terminal

- `POST /research/analyze`: existing synchronous `ResearchState` response.
- `POST /research/stream`: connection-scoped SSE for a new execution.
- `POST /research/{uuid}/resume`: explicit durable resume, synchronous response.
- `POST /research/{uuid}/resume/stream`: explicit durable resume over SSE.
- `GET /research/{uuid}/checkpoint`: private compatibility/expiry/resumability metadata.

Live research and all durable access require `X-Research-Key` (configured with
`RESEARCH_API_KEY`, falling back to `NOTIFICATION_API_KEY`). This is a single-operator
shared-key boundary, not per-user tenancy. IDs do not grant access. Public demo disables
models and durable access even when keys/settings exist. Local demo with persistence
enabled also requires the private key.

SSE emits actual graph-node start/completion/failure events, supervisor domain selection,
evidence-validation counts, cache status, usage and elapsed time. Intermediate messages
contain only allowlisted metadata, never prompts or raw tool/model output. Only the
validated final `ResearchState` is transmitted as a report. Local structured counters
record fixed event names without research content. Optional external LangSmith integration
was evaluated and deferred; no paid tracing service is required.

Two stream workers per API process and queues of 128 events bound concurrent work and
queued messages. A slow/full queue or disconnect signals cancellation. Budget reservations
and subsequent graph nodes stop; an in-flight network or database operation may finish.
Timeouts are cooperative, not a hard kill of database work. There is no durable SSE event
replay or automatic reconnection. `Last-Event-ID` does not restart execution. Repeating a
new POST starts a new execution; use the saved UUID and explicit resume for recovery.
Process restart loses event queues but retains PostgreSQL checkpoints when enabled.

The existing terminal uses fetch streaming so it can send private headers. It displays
selected/not-selected domains, pending/running/completed/failed/unavailable/interrupted
states, actual collection and synthesis progress, counters, cache status, execution UUID,
partial failures and the validated final report. Stop aborts the connection. Resume is
explicit and retains the original request. Keys remain in the password input, not storage.

## Dependencies and verification

Runtime pins are in `requirements.txt`; all transitives and hashes are in
`requirements.lock`, generated for Python 3.13. Docker and CI first install the security-pinned installer with
`python -m pip install --require-hashes -r requirements-bootstrap.lock`, then install
`python -m pip install --require-hashes -r requirements.lock`. The optional developer
command to regenerate the lock is `uv pip compile requirements.txt --universal
--python-version 3.13 --generate-hashes --output-file requirements.lock`; uv is not a
runtime dependency. Review dependency changes and rerun parity/security tests afterward.

Actual verification results and continuation instructions are recorded incrementally in
[the development handoff](research-development-handoff.md). Original backtest fixtures and
financial formulas remain unchanged. No live providers are used during automated tests.

Framework design references: [LangGraph graph API](https://docs.langchain.com/oss/python/langgraph/graph-api),
[persistence](https://docs.langchain.com/oss/python/langgraph/persistence),
[PostgreSQL setup](https://docs.langchain.com/oss/python/langgraph/add-memory),
[ChatGroq](https://docs.langchain.com/oss/python/integrations/chat/groq), and
[Groq structured outputs](https://console.groq.com/docs/structured-outputs).

## December 8 dashboard integration (verification pending)

Fundamental Analysis now includes an expandable valuation workspace with explicit DCF
inputs, stored candidate/source inspection, cash-flow bars and result tables. Advanced
scenario, sensitivity, reverse DCF, multiple, dividend and margin calculations use editable
JSON requests and the existing provider-free endpoints. Comparison tables reuse `/compare`
and retain complete response provenance. These interfaces still need browser verification
and usability refinement; comparison charts are pending.

The Research Terminal can receive the current explicit DCF assumptions using the workspace
transfer button. The existing Fundamental `valuation_inputs` and `valuation_dcf` tools
remain scoped; no fifth agent or new provider call was introduced. Other valuation methods
remain direct API calculations, not additional agent tools. All UI inputs are hypothetical.

Dedicated advanced financial controls now replace the required JSON workflow; JSON remains optional for developers. The focused valuation suite passed 32 tests outside the sandbox (64.18 seconds, one upstream warning). Browser verification remains pending.

Final valuation verification: comparison charts and sensitivity heatmap are implemented; valuation Chromium checks passed, including explicit DCF transfer and hypothetical report output. Focused valuation plus PostgreSQL recovery: 33 passed. See the development handoff for final regression and diagnostic results.

## December 10: sentiment and portfolio extensions

The four specialist domains remain unchanged. News and Sentiment now owns
`news_sentiment`, `news_sentiment_history`, `news_events` and
`news_sentiment_comparison` tools backed by immutable stored excerpts and versioned local
classifications. Strict historical snapshots require publication, first-observed
and classification availability. Server-rendered `sentiment_observation` evidence
retains source IDs, actual input, timestamps and model/method versions. No LLM
classifications or article counts are accepted as facts. The optional financial
sentiment model does not replace BGE embeddings or trigger retrieval at startup.

Quantitative Analysis and Risk owns four portfolio tools for holdings,
performance, risk and allocation. A private API first authenticates the local
owner, resolves a portfolio, and constructs one bounded snapshot. A Python-only
runtime capability restricts the graph to that scope and the Risk Agent; public
ResearchRequest JSON cannot manufacture a private capability. Tool results,
cache identities and validated `portfolio_observation` evidence carry owner,
portfolio, snapshot and methodology identities. Tools cannot mutate transactions.

Private portfolio research uses the existing SSE transport but remains ephemeral:
capabilities and personal ledger data are not written to durable checkpoints.
Ordinary research retains its separately gated durable recovery. External LLM
use for private snapshots additionally requires PORTFOLIO_LLM_ENABLED; default
false means local deterministic tools/evidence only. Public portfolio research
uses an independent fictional in-memory database, never the private engine.

Application migrations are now 1–4. The separate explicit checkpoint migration 2
reviews saver 3.3.0 after serializer remediation and preserves known old ledger
checkpoints; frozen checkpoint migration 1 remains unchanged. See
[security review](dependency-security.md), [sentiment](financial-sentiment.md),
[portfolio methodology and API](portfolio-analytics.md) and the latest handoff for
measured acceptance and limits.
