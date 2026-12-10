# Market Observatory

A financial research platform built around **Technical Analysis** and **Fundamental Analysis**, with News and Sentiment and Quantitative Analysis and Risk as supporting domains. Python/FastAPI, PostgreSQL, and a framework-free dashboard connect deterministic financial calculations with a four-agent LangGraph research workflow and scoped LangChain tools.

- Technical indicators, financial statements, profitability, liquidity and historical risk.
- Explicit FCFF/WACC and FCFE/cost-of-equity valuation, scenarios, sensitivity, reverse DCF, multiples, dividends and margin of safety.
- Stored financial provenance, missing-data disclosures and historical cutoff controls.
- Bounded research with validated evidence, persistent provider budgets, caching, optional durable checkpoints and SSE progress.
- An offline synthetic learning company; no price predictions or automated trading.

## Dashboard and operation

Open `/dashboard` on the configured API. Fundamental Analysis contains an expandable valuation and comparison workspace. Enter assumptions explicitly or load the clearly labeled hypothetical example. Advanced calculations provide labeled financial controls, with optional developer request editors. Stored candidates never silently become forecasts. The research transfer button attaches the current DCF assumptions to the next terminal submission.

Use an already configured, migrated development database:

```bash
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
PYTHON_DOTENV_DISABLED=1 .venv/bin/python -m pytest tests/test_valuation.py -q
```

Do not migrate an existing database without the documented backup and approval procedure. No new dependencies or configuration are needed for valuation. Public demo operation requires `DATA_MODE=demo` and `DEPLOYMENT_MODE=public_demo`.

## Documentation and verification

- [Financial methodology and valuation](docs/valuation.md)
- [Fundamental analysis and safe database setup](docs/fundamental-analysis.md)
- [Technical analysis](docs/technical-analysis.md)
- [Agent architecture](docs/agent-architecture.md)
- [Current handoff, verification commands and limitations](docs/research-development-handoff.md)
- [Historical implementation records](docs/implementation-history.md)

**402 tests passed, zero failures/skips.** Private checkpoint lookup, real SSE recovery and completed replay pass in Chromium with unchanged assertions. Verification includes disposable PostgreSQL 17.10/pgvector 0.8.2 migrations and dump/restore, real offline CPU embeddings and provisional retrieval evaluation. Exact results and current Docker limitations are recorded in the handoff.

The [financial filing backend](docs/financial-rag.md) now provides immutable SEC HTML ingestion, section-aware chunks, pinned local embeddings, PostgreSQL full-text and exact vector search, and hybrid rank fusion. Its synthetic evaluation is provisional and requires independent relevance review. Filing tools, APIs and dashboard integration remain the next phase within the existing Fundamental Agent; they are not enabled in the current research terminal.
