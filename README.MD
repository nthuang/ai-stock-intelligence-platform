# Market Observatory

**[Open the private dashboard](http://127.0.0.1:18001/dashboard)** after starting Docker Desktop manually. Use the [private operating guide](deploy/private/README.md) for this installation. The root Compose project is separate and can write data.

Choose a ticker or search by company on Overview. The price chart, financial highlights, company headlines and Ask AI follow that selection. Technical Analysis opens with candles, volume and trend indicators. Fundamental Analysis has annual, quarterly and trailing twelve-month results, valuation ratios, Business and Risks, and optional valuation models. News shows saved articles with publisher links. Recent headlines span calendar days. News Behind the Move keeps its stricter trading-session rules.

Settings holds the private key field, refresh controls and Advanced Tools. Open Advanced Tools for Screener, Compare, Portfolio, risk, filings and the full four-agent research interface. The short question box uses the same supervisor and validated evidence. In stored mode it answers from available evidence with live generation disabled. No key is saved by the app between page loads.

**Refresh is off by default.** A dedicated database writer, explicit provider scope and separate approval are required. The stored API cannot enable outbound calls on its own. See the [first refresh scope](deploy/private/README.md#first-controlled-refresh).

Overview and Fundamental Analysis keep expired quotes in a separate dated, fiscal-year reference panel. The market calendar, quote TTL and statement dates are independent. Historical requests exclude current quotes. Four-quarter metrics require reconciled inputs. A missing or incompatible result stays unavailable. Research highlights requested measures independently of model selection. NVDA risk windows covering November 23 carry a data-quality warning and a separate sensitivity where possible.

The [development handoff](docs/research-development-handoff.md) records current checks and remaining approvals. Historical procedures and the separate n8n template do not enable schedules or authorize provider access.

A financial research platform built around **Technical Analysis** and **Fundamental Analysis**, with News and Sentiment and Quantitative Analysis and Risk as supporting domains. Python/FastAPI, PostgreSQL, and a framework-free dashboard connect deterministic financial calculations with a four-agent LangGraph research workflow and scoped LangChain tools.

- Technical indicators, financial statements, profitability, liquidity and historical risk.
- Confirmed pivots and geometric chart patterns with explicit confirmation delays; configurable momentum, volume and volatility charts.
- Deterministic Stock Screener with editable presets, cross-domain filters, provenance, historical inspection and research transfer.
- Explicit FCFF/WACC and FCFE/cost-of-equity valuation, scenarios, sensitivity, reverse DCF, multiples, dividends and margin of safety.
- Stored financial provenance, missing-data disclosures and historical cutoff controls.
- Bounded research with validated evidence, persistent provider budgets, caching, optional durable checkpoints and SSE progress.
- Versioned news observations, optional local financial sentiment and historical coverage analytics with source-linked evidence.
- Private decimal/FIFO portfolio tracking, cash-flow-aware performance, risk, allocation and scoped read-only research.
- An offline synthetic learning company; no price predictions or automated trading.

## Dashboard and operation

Open [Overview](http://127.0.0.1:18002/dashboard#overview) in the isolated demo. Select a company by ticker or name. Read the closing date and reporting period separately. Point at the chart or focus it and use the arrow keys to inspect a session. The fictional June 2026 prices are historical examples.

- **Technical Analysis**, **Fundamental Analysis** and **News** share the selected company. Open Business and Risks or Advanced Valuation from Fundamental Analysis. Find historical risk, comparisons and the other advanced tools in Settings. In Valuation, start with the labeled hypothetical example or enter every assumption explicitly. Stored candidates never silently become forecasts.
- **Screener** finds matches in stored observations. Add a match to **Compare** to see up to four companies side by side. Changing the header company keeps the comparison intact.
- **Ask AI** on Overview accepts a question and chooses domains automatically. For the full report, open **Settings → Advanced Tools → AI Research Terminal**. Review the answer, open a numbered source, then expand Developer details for exact evidence. Use advanced settings for an explicit cutoff, period, benchmark or domains. A valuation transfer attaches the supplied assumptions to the next submission.
- **Portfolio** shows a fictional read-only account in public mode. Private access keys belong in **Settings** on a separate private instance.

See the [dashboard guide](docs/dashboard.md) for company selection, historical research and keyboard controls.

Stock Screener starts from the current monitored universe, with explicit custom subsets and a separate fictional DEMO option. Filters read stored data without provider calls. Missing metrics and current-only historical valuation gaps remain unavailable. Historical screening uses current membership and revised prices, with those limitations displayed. The Technical workspace's synthetic checkbox explicitly selects fictional DEMO history through June 2026; it does not alter real-company data. Passing a screen or matching a chart pattern implies no predicted return.

Use an already configured, migrated development database:

```bash
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
PYTHON_DOTENV_DISABLED=1 .venv/bin/python -m pytest tests/test_valuation.py -q
```

Do not migrate an existing database without the documented backup and approval procedure. No new dependencies or configuration are needed for valuation. Public demo operation requires `DATA_MODE=demo` and `DEPLOYMENT_MODE=public_demo`.

## Documentation and verification

```mermaid
flowchart LR
    UI[Market Observatory dashboard] --> API[FastAPI: typed and scoped APIs]
    API --> Calc[Deterministic financial services]
    API --> Graph[LangGraph supervisor]
    Graph --> Agents[Technical / Fundamental / News / Quantitative]
    Agents --> Calc
    Agents --> RAG[Source-linked filing retrieval]
    RAG --> PG[(PostgreSQL + pgvector)]
    Calc --> PG
    Models[Optional pinned local BGE and sentiment ONNX] --> RAG
    Models --> Calc
    Graph --> CP[(Private checkpoints)]
    Providers[Explicitly enabled bounded providers] --> PG
```

Offline fixture demonstration: use the isolated Compose commands in
[deployment](docs/deployment.md). Personal live research stays separate.
Measured offline warm medians include 2.56 ms for hypothetical DCF and 49.80 ms
for fictional portfolio reconstruction (five in-process SQLite samples; not
production latency). See [benchmark scope](docs/performance-benchmarks.md).

![Current fictional public dashboard](docs/ux-review/verified/desktop-overview.png)

[Mobile chart](docs/ux-review/verified/mobile-technical.png) · [Research and citations](docs/ux-review/verified/desktop-research-result.png) · [Laptop gallery](docs/ux-review/verified/laptop.jpg) · [Original design](docs/ux-review/before/contact.jpg)
Three independently generated companies and two fictional benchmarks are separate
from historical regression fixtures and private live data. See [public acceptance and startup](docs/fictional-public-demo.md)
and the [five-minute walkthrough and resume alternatives](docs/recruiter-walkthrough.md).

- [Financial methodology and valuation](docs/valuation.md)
- [Fundamental analysis and safe database setup](docs/fundamental-analysis.md)
- [Technical analysis](docs/technical-analysis.md)
- [Stock screening API, methodology and offline verification](docs/stock-screening.md)
- [Financial sentiment, model setup and measured evaluation](docs/financial-sentiment.md)
- [Private portfolio accounting, APIs and analytics](docs/portfolio-analytics.md)
- [Dependency security remediation](docs/dependency-security.md)
- [Financial RAG operator checklist and bounded real-company pilot](docs/financial-rag-operator-checklist.md)
- [Agent architecture](docs/agent-architecture.md)
- [Current handoff, verification commands and limitations](docs/research-development-handoff.md)
- [Release checklist](docs/release-readiness.md), [upgrade operations](docs/operations.md) and [live validation approvals](docs/live-provider-validation.md)
- [Historical implementation records](docs/implementation-history.md)

**526-test full regression passed, zero failures/skips.** Eight original browser harnesses, fictional public workflows and private durable recovery passed. Docker base/optional builds, isolated startup/restart, PostgreSQL/pgvector dump/restore and real network-disabled BGE/sentiment inference passed locally. Frozen retrieval integrity and the unchanged backtest passed; the all-profile dependency audit reports zero known vulnerabilities. Human review, approved live-provider acceptance and hosted CI remain pending; see the handoff.

The [financial filing workspace](docs/financial-rag.md) integrates immutable SEC sources, local BGE embeddings and PostgreSQL hybrid retrieval with scoped Fundamental Agent tools, exact attributed excerpts, historical comparisons and pinned durable recovery. Explore Business Research under Fundamental Analysis; the public demo uses labeled fictional filings and fixture vectors. [Independent relevance review](docs/filing-relevance-review.md) is pending: synthetic evaluation scores are not real-issuer investment accuracy.
