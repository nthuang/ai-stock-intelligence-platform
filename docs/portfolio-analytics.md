# Private portfolio analytics

The Portfolio workspace extends the existing Quantitative Analysis and Risk
domain. It uses stored market data and user-entered transactions. No brokerage
connection, order execution, price forecasting or target optimization is included.

## Journal, accounting and privacy

Application migration 4 adds named portfolios and an append-only journal. Each
portfolio has one currency and the configured local owner. This is **single-owner
authentication**, not multi-tenant identity. `PORTFOLIO_API_KEY` is required in
`X-Portfolio-Key`; the research key does not grant access. Private routes reject
all public-demo access even with the key. Responses use no-store; the dashboard
keeps the key only in memory. Lock clears displayed private data and aborts SSE.
Do not publish a local private deployment without appropriate transport/security.

Exact decimal strings (or JSON integers, never JSON floats) encode quantities and
money, up to 28 digits/10 decimal places. Internal arithmetic uses a 60-digit
decimal context. Inputs require aware nonfuture timestamps, consistent currency,
positive amounts and supported transaction fields. Buy, sell, deposit, withdrawal,
dividend, fee and explicitly manual split are supported. Chronological replay
rejects insufficient cash/shares, including deficits introduced by backdating.
Idempotency keys safely replay identical requests and reject changed bodies;
exact duplicate transactions require explicit acknowledgement. Preview validates
the same journal without writing. No corrections/deletion are supported yet.
Limits: 20 portfolios, 2,000 entries per portfolio, 20 open positions.

FIFO lots include purchase fees in basis. Partial sales consume oldest lots;
realized P/L = net sale proceeds minus consumed basis. Sale fees reduce proceeds
once. Dividends add cash/income; standalone fees reduce cash once. Manual splits
change quantities without changing basis. Fractional shares remain decimals.
This is investment accounting, not tax-reporting accuracy.

Holdings use the latest stored closed-session endpoint, with price date,
observation time, completed/provisional/unknown provenance and staleness. Missing
prices produce unavailable total valuation, never zero or forward-filled values.
Stored quote currency is USD: non-USD invested portfolios cannot be valued without
an FX source. Cash-only portfolios can use their declared currency. Corporate
actions are explicitly unverified; current values are indicative. Manual splits
withhold historical returns/XIRR because adjusted-price compatibility is unknown.

## Performance formulas

Historical replay follows actual transactions, not today's holdings applied
backwards. At each stored daily close, `V = cash + sum(shares * close)`.
External flows are deposits minus withdrawals. Investment gain over the period
is `Vend - Vstart - net external flows`; dividends/fees are internal portfolio
events. Separate realized, unrealized, dividend, fee and contribution fields avoid
confusing an account balance increase with investment return.

Where supported, daily cash-flow-adjusted return is
`r = Vend / (Vprevious + external_flow) - 1`. This convention is valid for explicit
start-of-day midnight-UTC flows, or cash-only funding before investment activity
with no previous-close invested assets. Unknown-timing invested flows, or a sale
followed by a midday contribution, withhold TWR/risk rather than approximate an
unobserved event-time valuation. Daily returns link geometrically:
`cumulative = product(1+r) - 1`. This is not exact intraday TWR or GIPS compliance;
true event-time subperiod valuation is outside this implementation. Missing
required daily prices also withhold full-period TWR; no interpolation is used.

XIRR uses actual timestamp fractions of a 365-day year, negative initial funding,
signed external contributions/withdrawals and positive terminal value. It solves
`sum(CF_i / (1+r) ** years_i) = 0` with bounded log-rate bisection (100 iterations,
approximately -99.9999% to 1e8%). Coalesced conventional cash-flow signs are
required; nonconventional/ambiguous patterns, invalid brackets, overflow or lack
of convergence return unavailable. This conservative restriction does not claim
that every rejected cash-flow sequence has multiple roots. Endpoint-supported
XIRR can remain available when intervening missing closes prevent TWR.

Queries cap history at 366 calendar days/254 closed sessions, 50 historical
symbols and 15,000 price rows, with shared read-only deadlines. UTC normalization
precedes calendar/session selection, including date-line and year boundaries.

## Risk, benchmark and exposure

Risk reuses existing quantitative metrics on actual cash-flow-adjusted wealth.
Windows are 20–126 daily observations, default 60; insufficient complete windows
return unavailable. Sample volatility annualizes with sqrt(252). Sharpe uses
zero risk-free rate. Sortino uses zero minimum acceptable return and downside
root-mean-square over the full window. Beta uses common-window covariance and
benchmark variance. Tracking error annualizes the standard deviation of aligned
active returns. Maximum drawdown and underwater duration use linked wealth.
All outputs reject nonfinite numeric results.

Real SPY/QQQ observations are required for real benchmark calculations; the
offline portfolio uses a labeled fictional benchmark. Portfolio/benchmark dates
share a valuation baseline. Benchmark close returns are price-only, while the
portfolio includes entered dividends and fees; the difference is not total-return
alpha. No VaR or future loss probabilities are assigned.

Allocation includes company/cash weights, largest positions, top-three/top-five
concentration, equity-normalized HHI/effective position count and available common
window correlations. Missing sector metadata is **unknown**. Complete-case
current-weight covariance risk contributions are separately labeled hypothetical;
they are not realized historical position attribution. More correlated names do
not necessarily improve diversification. Optional user-supplied target fractions
must sum exactly to one, including explicit CASH. Differences and hypothetical
amounts do not execute or recommend trades.

## APIs, dashboard and Quantitative Agent

All `/portfolios` routes require the private header and owner scope:

| Method | Path | Purpose |
| --- | --- | --- |
| GET/POST | `/portfolios` | List/create named portfolios |
| GET | `/portfolios/{id}` or `/holdings` | Cutoff holdings and accounting |
| GET/POST | `/portfolios/{id}/transactions` | Paginated immutable history/append |
| POST | `/portfolios/{id}/preview` | Validate proposed journal effects |
| GET | `/portfolios/{id}/performance` or `/risk` | Actual-ledger analytics |
| GET/POST | `/portfolios/{id}/allocation` | Exposures/explicit target differences |
| POST | `/portfolios/{id}/research` or `/research/stream` | Scoped read-only research |

Aware cutoff/start, window and SPY/QQQ benchmark queries are bounded and validated.
FastAPI `/docs` contains typed contracts. The dashboard provides transaction
preview/record/history, holdings transfers to Technical/Fundamental/Valuation/
Research/comparison/screening, value/return/benchmark/drawdown charts and allocation.
Its fictional example uses a completely separate in-memory database through
`GET /portfolio-demo` and `/portfolio-demo/research/stream` in demo mode only.

Four existing Risk Agent tools consume one server-authorized portfolio snapshot.
Model arguments cannot select another portfolio or write transactions. Cache and
evidence identities include owner, portfolio, snapshot and methodology. Private
research is **ephemeral**: it does not persist capabilities or offer checkpoint
resume. Ordinary research durable checkpoints/SSE remain available and tested.
`PORTFOLIO_LLM_ENABLED=false` by default prevents private data reaching an external
LLM even if its credentials exist; opt-in requires separate operator choice.
Deterministic provider-free tools and validated evidence still execute with it off.

## Safe verification

Use a disposable PostgreSQL/pgvector cluster and Python environment from the
handoff. Never point these checks at personal records or a live database.

```bash
PYTHON_DOTENV_DISABLED=1 python -m pytest tests/test_portfolio.py tests/test_portfolio_performance.py -q
PYTHON_DOTENV_DISABLED=1 python -m scripts.evaluate_portfolio_demo --output /tmp/portfolio-demo.json
PYTHON_DOTENV_DISABLED=1 python -m scripts.check_application_browsers --harness portfolio
PYTHON_DOTENV_DISABLED=1 python -m scripts.check_application_browsers --public-demo --harness portfolio
```

The browser helper requires explicit `TEST_DATABASE_URL`, matching local Chromium
and `NODE_PATH` for Playwright. It creates/cleans only random test schemas. The
committed `data/processed/portfolio_descriptive_demo.json` is a reproducible
fictional descriptive artifact, separate from protected original backtest results.
