> Historical record: superseded by the compiled LangGraph implementation. See [current architecture](agent-architecture.md).

# Evidence-grounded financial research

Checkpoints 3–5 are implemented; checkpoint 6 has offline workflows, CI and local
verification, with Docker build/smoke verification blocked by the local Docker daemon.
This is bounded model-assisted research: Groq selects observations, interpretation types,
follow-up tools and report order. Python validates predicates and renders factual values
and explanatory text. It is not unconstrained prose generation or autonomous trading.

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
 R[Validated request] --> S[Deterministic supervisor]
 S --> D[Provider-free simple answer]
 S --> C[Clarification]
 S --> E[Scoped financial and news tools]
 E --> P[Parallel PostgreSQL evidence collection]
 P --> K[Observation-aware cache and single-flight lock]
 K --> A[Domain specialist selects evidence and interpretation]
 A --> T[Optional permitted follow-up tool]
 T --> A
 A --> V[Evidence and predicate validation]
 V --> Y[Model orders validated findings]
 Y --> Z[Server-rendered research report]
 K --> Z
```

## Specialist behavior and shared state

`analysts.py` keeps four distinct policies with a common validation/execution loop:

- Technical: historical trend, momentum, SMA/EMA position, RSI/MACD, ranges, volume and
  crossover context; permitted technical summary/history tools.
- Fundamental: profitability, comparable growth, cash generation, leverage, liquidity,
  valuation and filing evidence; permitted fundamental summary/history tools.
- Risk: volatility, beta, Sharpe, drawdown, returns and correlations; risk metrics tool.
- News: reported events and uncertain possible influences; financial news tool with
  existing publication/session filters, Tavily, bounded RSS fallback and exact excerpts.

A specialist receives eligible observations and can choose one follow-up tool on its first
model turn. Every proposal is validated for tool name, domain ownership, approved company
scope, and extra fields. A second model turn can interpret the new evidence but cannot
start another loop. Rejected proposals are recorded; no arbitrary code, SQL, URLs,
financial refresh, notifications or trades are exposed. Existing deterministic history
requests remain supported. These are observable decisions, not stored chain-of-thought.

Typed state contains request/plan, captured cutoff, evidence, provenance, analyst findings,
rejections, warnings, execution events, usage, cache status and final report. Model-backed
findings and deterministic fallback findings are explicitly distinguished. No claim of
higher accuracy than a single-agent system has been measured.

## Evidence and validation

`validation.py` assigns content-addressed IDs incorporating company, metric, exact value,
unit, period and provenance. Financial evidence preserves SEC observation IDs, supporting
rows, currency and input periods. Technical evidence preserves sessions and observation
status; risk evidence preserves windows, benchmark and methodology. News evidence retains
publication timestamps, article metadata and retrieved text.

Models cannot supply free-form numeric claims or replacement units/dates. The accepted
schema identifies an eligible evidence ID, matching company, and allowed interpretation.
Extra numerical fields, prose, URLs and fabricated references are rejected. Predicate
checks go beyond citation existence: positive growth, negative free cash flow, elevated
RSI and above/below-average positions must match the stored values. Other metrics receive
fact/definition context rather than unsupported evaluative conclusions.

News uses the existing exact source excerpt and topic validator. Its conditional influence
text does not assert causation. Retrieved text remains untrusted; source errors, omitted
context and ambiguous publication timing remain limitations. Browser rendering uses text
nodes and only HTTP(S) source links.

`synthesizer.py` accepts only an
ordering of already validated finding IDs and preserves omitted contrary findings. The
server assembles domain sections, potential financial strengths/weaknesses, data gaps and
limitations. Positive reported growth alongside a negative moving-average distance is
explicitly presented as coexisting observations, not forced agreement. Unsupported
synthesis falls back to the validated findings. Interpretation taxonomy is deliberately
finite; open-ended business narratives and complex causal theses remain outside its scope.

## Current versus historical research

All workflow reads share a captured UTC boundary. An explicit historical cutoff is passed
through to fundamentals and excludes current Yahoo snapshots. For current research,
fundamentals receives `cutoff=None, now=captured_boundary`: existing valuation checks
require a cached dated snapshot no later than that boundary. No Yahoo refresh occurs.
Price replay uses current stored revisions, not vintage quotes. Technical/risk/news tools
use completed exchange sessions; intraday market-move explanation is not implemented.

Tools bound companies to four, histories to four financial periods / 60 technical rows,
and return windows to 126 sessions. Financial audit rows remain available in evidence.
Technical evidence indexes at most three recent indicator snapshots and ten events per
company; raw tool history remains bounded separately. Prompts include at most 40 evidence
items per company and omit repeated SEC audit rows. Serialized model input is capped at
120,000 characters and model output at 32,000 characters / 2,000 completion tokens.

## Budgets, caching and execution

`provider.py` is the sole Groq boundary reachable through the agent workflow. It uses the
existing configured model and OpenAI-compatible client with **SDK retries disabled**.
Neither `research.grounded_narrative` nor `ai_summary.generate_summary` is nested; their
legacy retry paths cannot evade workflow accounting. Existing `/ask` news remains on its
original path and is not governed by the new agent-only LLM quota.

Default live limits: four domains, three tool invocations per domain, twelve total tools,
six LLM attempt reservations including follow-ups and synthesis, eight physical news
requests, 32 steps and a 90-second deadline. Each specialist interpretation has a 25-second
cooperative deadline; model HTTP timeout is at most 20 seconds and remaining request time.
Offline default LLM allowance is zero. One tool can batch up to four companies; it is not
one SQL query. Cache hits consume steps but not duplicate tool reservations. Failed and
malformed attempts are not refunded. There are no automatic model retries.

Persistent counters reuse `NewsUsage` with separate `ld:/lm:` request and `td:/tm:` token
namespaces, fitting its existing 16-character key. PostgreSQL advisory locks serialize
reservations; process locks support SQLite tests. Charges commit before network access.
Defaults are 20 requests/day and 200/month, configurable; zero disables consumption.
Provider-reported total tokens are recorded when available. A ledger failure fails closed;
missing token metadata is not estimated. No schema migration is required.

News retains its persistent Tavily limits/cache. A context-local guard reserves shared
request allowance immediately before each actual Tavily or RSS operation; cache hits do
not reserve network calls. Historical cutoff searches have separate cache identities.
Tavily and RSS transport calls are bounded; no legacy nested LLM calls are used.

`cache.py` reuses `NewsCache` with hashed agent-specific identities. Keys include request,
model, methodology version, full source-report fingerprints and news evidence. Revisions
to warm-up prices or older financial inputs invalidate cached results even if latest
headline values happen to match. Current request timestamps are excluded from identity;
explicit historical cutoffs are included. Successful reports default to a five-minute TTL.
Partial generations are not cached as successes. A cross-worker advisory lock deduplicates
model work; concurrent equivalent requests receive an explicit in-progress warning.
Financial evidence is still read before cache lookup to establish freshness.

Independent initial evidence reads run concurrently on PostgreSQL with separate service
connections; SQLite remains sequential. Results merge in plan order. Model interpretation
runs sequentially to share the six-call allowance conservatively. Pending futures can be
cancelled, but running database reads are **not forcibly interrupted**. Deadlines are
checked between operations; HTTP transport timeouts do not guarantee hard wall-clock
cancellation of all underlying work. Partial failures retain available observations.

## API, dashboard and offline mode

`POST /research/analyze` accepts `ResearchRequest`; `/ask` remains unchanged. Example:

```json
{"question":"Analyze Apple momentum and profitability","companies":["AAPL"],
 "domains":["technical","fundamental"],"mode":"learning","benchmark":"SPY",
 "period":"annual","cutoff":"2026-04-24T23:00:00Z"}
```

For live access, supply `X-Research-Key` matching `RESEARCH_API_KEY` (or the existing
notification key if no separate research key is configured). Model execution requires
`RESEARCH_LLM_ENABLED=true` and the existing Groq key/model. `RESEARCH_LLM_DAILY_LIMIT`,
`RESEARCH_LLM_MONTHLY_LIMIT`, `RESEARCH_CACHE_TTL_SECONDS` and `RESEARCH_PARALLEL` are
optional controls documented in `.env.example`. No private `.env` was edited.

The AI Research Terminal has company/domain selection, learning/research styles,
benchmark/period/cutoff controls, findings, evidence/provenance, gaps and actual execution
statistics. It shows request loading only, not fabricated intermediate agent progress.
Existing simple answers expose their technical/fundamental/price contexts in a detail view.

Public demo always disables models and external news, even if credentials are present.
The offline-example button selects committed price fixtures and the explicitly synthetic
DEMO financial company at a historical cutoff. Missing company financials and news are
shown as gaps. No fake actual-company filings or invented news are introduced. Fallback
interpretations are deterministic and labeled; this demonstrates workflow and validation,
not a live model run. Existing notification/watchlist protections remain intact.

## Verification and limitations

Focused and full verification results, startup commands and remaining checks are in
[the handoff](research-development-handoff.md). New tests cover tool selection, rejected
claims, stable IDs, numerical identity, source excerpts, offline restrictions, current vs
historical valuation behavior, persistent reservations, token accounting, cache reuse and
invalidation, timeouts, API controls and parallel PostgreSQL evidence collection.

Live Groq/Tavily/SEC/Yahoo quality and rate-limit behavior were not exercised. Model
selection quality is not measured by mocked tests. The finite interpretation catalog,
completed-session news, cooperative cancellation, and in-process demo rate limits are
intentional boundaries, not claims of unrestricted research autonomy.
