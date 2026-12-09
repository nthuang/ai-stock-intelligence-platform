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

Verification: **339 tests passed, zero failures/skips**, including disposable PostgreSQL recovery and original backtest checks. Focused valuation/recovery: **33 passed**. Valuation/comparison, technical, fundamental and research Chromium harnesses passed. Docker build and isolated demo HTTP smoke passed; dependency audit found no known vulnerabilities. The separate private-recovery browser check remains unresolved (checkpoint lookup timeout); see the handoff.

Next phase: [qualitative financial RAG plan](docs/financial-rag-plan.md), using filing excerpts within the existing Fundamental Agent. No RAG runtime is implemented yet.
