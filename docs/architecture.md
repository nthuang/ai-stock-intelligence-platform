# Application architecture

Market Observatory serves the dashboard and typed HTTP endpoints from a single FastAPI application. PostgreSQL stores normalized observations, provenance, caches and job state. Local inference and the research graph run in the application process. The fictional deployment needs neither a worker fleet nor an external model endpoint.

## Follow a request

1. [Dashboard](../backend/static/dashboard.html) and [daily workflows](../backend/static/everyday.js) turn company selection into reads. Technical and fundamental analysis share the selected symbol. Settings contains the advanced tools.
2. [FastAPI](../backend/main.py) registers routes and verifies the data mode at startup. [Access checks](../backend/access.py) protect private mutations and bound anonymous demo traffic. Open `/docs` or `/openapi.json` on a running instance for request types, parameters and responses.
3. SQLAlchemy reads stored data. Domain code computes metrics and returns dates, units and unavailable reasons. Research uses the same services. See [financial methodology](financial-methodology.md) and [AI research](ai-research.md).
4. [Versioned migrations](../backend/migrations/) run before ingestion. Filing storage and local vector search have additional schemas. An existing database must pass schema checks before use.

| Request | Purpose |
| --- | --- |
| `GET /health`, `GET /tickers` | Identify mode, freshness and companies |
| `GET /technical/DEMO` | Inspect time series, indicators and structure |
| `GET /fundamentals/DEMO?period=annual` | Inspect annual facts, metric availability and history |
| `GET /news/recent/DEMO` | Read saved headlines without refreshing |
| `POST /research/analyze`, `POST /research/stream` | Request a report or stream its progress |
| `GET /updates` | Inspect job state, usage and source freshness |

## Private refresh path

The [scheduler](../backend/updates.py) stores deadlines in UTC and applies the exchange calendar in Pacific time. Persisting the next deadline before dispatch favors skipping a missed run over repeating an uncertain request. Manual and scheduled jobs share a lock and [durable accounting](../backend/refresh_accounting.py). A cache hit consumes no transport attempt. Before dispatch the writer reserves capacity, including auxiliary requests. A missing receipt blocks that provider for review. A received failure can trigger cooldown. Neither path retries automatically.

| Source | Policy when enabled |
| --- | --- |
| Prices | Exchange days at 15:15 Pacific. Validate overlapping bars, append new sessions and keep original observations. |
| Valuation | Exchange days at 17:00 Pacific. Require the relevant close and compatible inputs. |
| SEC | Daily at 18:00 Pacific. Check submissions first, then facts for new filings. Separately cap document downloads. |
| News | At least six hours between scheduled batches, including weekends. Allow more time as watchlist size or credit use grows. Basic and advanced searches cost one and two credits respectively. |

Provider budgets are independent. Ordinary navigation does not initiate a scheduled job. A success timestamp for one source says nothing about another. The [public profile](deployment.md) has no live writer or schedule.
