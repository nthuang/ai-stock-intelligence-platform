# Financial research workflow — checkpoint 2

This is a tested orchestration foundation, not a completed model-backed multi-agent
research product. It collects deterministic financial evidence. Specialist interpretation,
claim validation, synthesis, persistent LLM quotas, and the public research API remain
later checkpoints. Existing `/ask` behavior is unchanged.

## Architectural decision

A dry-run resolver check on December 1, 2026 used the actual Python 3.13 environment and
all pins in `requirements.txt`:

```bash
.venv/bin/python -m pip install --dry-run langgraph -r requirements.txt --disable-pip-version-check
```

Resolution succeeded for LangGraph 1.2.25; no pinned dependency conflict was reported.
It proposed 20 additional packages, including langchain-core 1.8.5, LangGraph checkpoint,
prebuilt and SDK packages, and LangSmith. Nothing was installed. This checks package
metadata compatibility, not runtime interoperability.

The chosen implementation is a small Python workflow with Pydantic contracts. The current
execution is a bounded, acyclic sequence of optional domain nodes with conditional history
reads. Native Python makes its allowlist, budget reservations, and state transitions easy
to inspect without adding an unused persistence/runtime stack. Reevaluate LangGraph when
durable resume or more complex recovery becomes a demonstrated requirement. Existing Groq
uses the OpenAI-compatible client; no separate Groq SDK or model is required.

```mermaid
flowchart TD
    R[Validated research request] --> S[Deterministic supervisor]
    S --> D[Existing deterministic answer]
    S --> C[Clarification]
    S --> P[Approved companies and domains]
    P --> T[Technical stored evidence]
    P --> F[Fundamental stored evidence]
    P --> Q[Quantitative stored evidence]
    P --> N[News explicitly unavailable in this checkpoint]
    T --> H[Optional bounded history read]
    F --> H
    H --> M[Ordered structured results and usage]
    T --> M
    F --> M
    Q --> M
    N --> M
```

Nodes currently execute sequentially. Parallel specialists and forced cancellation are
not implemented. The diagram shows conditional paths, not parallel execution.

## Contracts and responsibilities

- `state.py`: strict request fields, plan, limits, usage, tool results, execution events,
  research ID, shared cutoff, status, and JSON-serializable state. Unknown input fields
  are rejected. Company count is at most four. Benchmark, period, domains, window sizes,
  aware past cutoffs, and duplicate companies/domains are validated.
- `supervisor.py`: select only relevant domains, reject unsupported company scopes,
  clarify ambiguous historical requests, and preserve the simple-answer route. No model
  planning or private reasoning is stored.
- `tools.py`: closed typed registry, domain ownership, company scope enforcement,
  bounded output histories, service reuse, and sanitized failure results. Tool arguments
  cannot override cutoff, benchmark, period, database queries, or provider permissions.
- `budgets.py`: atomic request-local reservations; failed attempts count. Cache hits
  consume a step but not another service-call reservation. Default limits are 16 steps,
  12 tool invocations, three per domain, zero model calls, and 30 seconds.
- `graph.py`: validated request → plan → selected stored-data reads → ordered results;
  conditional history reads, partial failures, usage, and elapsed time.

A tool invocation may batch up to four approved companies. It does not mean one SQL query:
existing services own their bounded queries. Budgets are in-process request protections,
not persistent daily/monthly provider quotas. Changing `llm_calls` permits reservation
accounting only; no model integration exists in this checkpoint.

## Read-only tools

| Domain | Allowed tools | Source | Output bound |
| --- | --- | --- | --- |
| Technical | `technical_summary`, `technical_history` | Existing technical report | Latest metrics, metadata; at most 60 history rows and 60 events |
| Fundamental | `fundamental_summary`, `fundamental_history` | Existing fundamental report | Metrics, filing provenance; at most four reporting periods |
| Risk | `risk_metrics` | Existing quantitative report | Approved companies and their correlations; request windows capped at 126 sessions |
| News | None yet | Existing news path remains available through `/ask` | Explicit unavailable result in this workflow |

Only Python-defined functions can execute. No SQL, URL, shell, code, refresh, notification,
watchlist mutation, or trade interface is exposed. Service-owned connections are opened
and closed by the existing reports. Request-local cached results are copied on return.
No financial formulas have been duplicated.

All workflow reads share one captured UTC cutoff. Quantitative reads end at the last
completed exchange session. Price history is reconstructed from current stored revisions.
Passing a fixed cutoff to fundamentals deliberately excludes current Yahoo valuation
snapshots; missing historical valuation is retained. Accounting periods and source rows
are preserved. Data availability is independent of execution status: consult result
payloads for stale or missing metrics.

The cooperative deadline is checked before and after service reads. It does not kill a
running database call. Harder per-agent timeouts, cancellation, concurrent execution,
persistent LLM budgets, source-aware report caching, and retry policies belong to
checkpoint 4. No retry or provider call occurs in the current workflow.

## Local use

There is no new HTTP endpoint yet. Against an already migrated development database:

```python
from backend.db import engine
from backend.agents.graph import run

result = run(engine, {
    'question': 'Analyze Apple momentum and profitability',
    'companies': ['AAPL'],
    'cutoff': '2026-01-03T00:00:00Z',
    'period': 'annual',
})
print(result.model_dump_json(indent=2))
```

Examples: `Analyze Tesla momentum and long-term trend`, `Analyze Microsoft profitability
and financial health`, `Analyze Apple risk`, or `Give me a comprehensive analysis of
Amazon` (the latter explicitly includes the pending news domain). Simple questions such
as `What does P/E mean?` bypass the workflow. Broad historical questions must use the typed
cutoff field; broad relative-period requests ask for explicit cutoff/session settings instead
of silently using the default window. Simple `/ask` questions retain checkpoint-1
natural-language date and weekly-session handling.

## Tests and next checkpoint

```bash
.venv/bin/python -m pytest tests/test_agents.py -q
.venv/bin/python -m pytest -q
.venv/bin/python -m compileall -q backend
.venv/bin/python -m pip check
```

Tests cover planning, scope conflicts, strict arguments, deterministic bypass, real
read-only SQL, numerical identity, serialization, conditional history, failed-domain
isolation, error redaction, duplicate calls, concurrent budget reservations, and cutoffs.
Model and provider calls are blocked/mocked. No accuracy improvement over a single agent
has been established.

Next: implement checkpoint-3 specialist investigation and synthesis using stable evidence
IDs and validated claims. Treat news as untrusted evidence and preserve the existing exact
excerpt validator. Do not enable nested provider/model calls before shared request budgets
cover them; persistent quotas and caches remain checkpoint 4. Then integrate the research
API/dashboard and complete the offline demonstration and deployment verification.
