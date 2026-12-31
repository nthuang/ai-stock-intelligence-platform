# Market Observatory — AI-Powered Stock Research Platform

Market Observatory is a personalized financial research platform that brings automated market data, financial statements, company news and evidence-grounded AI research into one dashboard. When a stock moves, the dashboard helps answer three questions. **What changed? What did the company report? Which evidence supports the explanation?**

Select a company, compare its price trend with reported performance, then ask a question and inspect the observations behind the answer. The application calculates financial metrics in Python, tracks when evidence became available and keeps provider calls separate from ordinary dashboard reads.

![Fictional Overview with a price chart, key financials and Ask AI](docs/images/overview.png)

## Explore the application

| [Technical Analysis](docs/images/technical.png) | [Fundamental Analysis](docs/images/fundamental.png) |
| --- | --- |
| ![Candlesticks and moving averages for a fictional company](docs/images/technical.png) | ![Annual financial statements and missing valuation inputs](docs/images/fundamental.png) |
| Explore price, volume, trend structure and confirmed pivots. | Compare annual, quarterly and trailing results with reporting dates. |

[News](docs/images/news.png) pairs dated headlines with excerpts and optional local sentiment. **Ask AI** on Overview answers from scoped evidence. **Settings** shows refresh state in private mode and keeps screening, comparison, portfolio scenarios and the filing explorer under Advanced Tools.

<details>
<summary>See the fictional news feed and an offline answer with supporting evidence</summary>

![Dated fictional headlines](docs/images/news.png)

![Offline technical answer with expandable evidence](docs/images/ask.png)

</details>

## How it works

```mermaid
flowchart LR
    P[Market data · SEC · News] --> R[Private scheduled ingestion]
    R --> V[Validate · deduplicate · timestamp]
    V --> DB[(PostgreSQL + pgvector)]
    DB --> C[Financial calculations]
    DB --> H[Hybrid filing retrieval]
    DB --> N[Local sentiment]
    C --> G[LangGraph research]
    H --> G
    N --> G
    G --> E[Validate findings and citations]
    E --> A[FastAPI]
    C --> A
    A <--> U[Browser dashboard]
```

- **Automated ingestion.** Separate jobs refresh closing prices, valuation snapshots, SEC filings and news. Persistent reservations track logical work, outbound attempts and provider credits across restarts. Jobs reuse cached results and stop uncertain dispatches for review.
- **Four-agent research.** A LangGraph supervisor routes questions to Technical, Fundamental, Quantitative and News specialists. They use scoped tools. The server checks evidence references and renders findings. Private deployments can use Groq on demand. The demo uses deterministic analysis.
- **Financial RAG.** SEC documents become versioned sections and passages. PostgreSQL full-text search and local BGE vector retrieval rank eligible passages. Reciprocal rank fusion combines their results and preserves links to source sections.
- **Evidence quality.** Fiscal periods, filing availability and observation timestamps constrain historical research. Missing inputs remain unavailable. The local financial news classifier describes tone and can abstain.

**Stack** · Python 3.13, FastAPI, SQLAlchemy, PostgreSQL 17, pgvector, pandas, NumPy, LangGraph, LangChain, ONNX Runtime, JavaScript, SVG, Docker Compose, pytest and Playwright.

## Run the fictional demo

Use Docker Compose v2.24.4 or newer from a clean checkout. This profile creates its own database and needs no API keys.

```sh
docker compose -p observatory-fictional --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml up --build -d --wait api
```

Open [the dashboard](http://127.0.0.1:18002/dashboard). Select **DEMO**, ask “Explain its technical trend,” then expand a source. Try **DEMOL** for statement analysis. All screenshots use fictional data. Live transport, scheduled updates and private portfolio access are disabled in this profile.

## Verification and limits

**686 tests passed with all opt-in fixtures enabled.** The checks cover database transactions, refresh accounting, historical cutoffs, financial math, evidence validation and public access restrictions. Browser checks exercise desktop and mobile workflows. The [original backtest](data/processed/backtest_metrics.json) reproduces byte-for-byte across 123 sessions and 85 trades.

A reproducible calculation does not establish investment performance. Model-selected findings still need source review. Retrieval and sentiment labels await independent review. Coverage varies by company, older records can lack observation times, and a delayed feed can leave the latest quote stale. This is an educational research application.

## Engineering guides

[Architecture and API](docs/architecture.md) · [Financial methodology](docs/financial-methodology.md) · [AI research and retrieval](docs/ai-research.md) · [Tests and evaluation](docs/evaluation.md) · [Deployment](docs/deployment.md)
