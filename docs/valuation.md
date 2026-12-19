# Valuation research

Valuation belongs to the Fundamental Analysis domain. Technical and Fundamental are the
primary analysis pillars; News and Quantitative/Risk support them. Internal domain IDs
remain technical, fundamental, news and risk. Qualitative filing RAG, automated sentiment,
screening and portfolio research are not implemented in this phase.

## Contracts and financial methodology

`valuation_schemas.py` requires explicit, finite inputs, decimal-fraction annual rates,
unscaled currency amounts, positive shares, timezone-aware valuation/reference dates and
matching currencies. The starting cash flow is for the financial period ending by the
valuation date. All client-entered values are labeled user assumptions or hypothetical;
clients cannot label them independently verified financial observations.

FCFF uses WACC. Enterprise/operating value is bridged to equity by adding explicitly
specified cash and nonoperating assets and subtracting debt and other claims (for example
preferred equity and minority interests). Every bridge component, including zero, is
explicit. FCFE uses cost of equity and is already an equity cash flow; an enterprise bridge
is rejected to avoid double-counting debt/cash. Operating cash flow minus capex is neither
automatically unlevered FCFF nor fully specified FCFE.

Conceptual preparation formulas: FCFF = EBIT × (1 − operating tax rate) + noncash
charges − capex − change in operating noncash working capital. FCFE may be prepared as
CFO − capex + net borrowing only after confirming cash-flow classification and financing
coverage. The existing mapping has CFO, capex, operating income, D&A and interest expense,
but no reliable operating tax allocation, noncash working-capital change or net borrowing.
These gaps must not be replaced with zeros. No ingestion mapping is weakened.

References: [CFA Institute free cash flow valuation](https://www.cfainstitute.org/insights/professional-learning/refresher-readings/2026/free-cash-flow-valuation)
and [Damodaran financial definitions](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/definitions.html).

## DCF

For annual end-of-year forecasts: CF[t] = CF[t−1] × (1 + growth[t]); PV[t] = CF[t] /
(1 + discount)^t. A single growth rate repeats over the horizon; otherwise one rate per
year is required. Horizon is 1–20 years. Terminal CF = CF[n] × (1 + terminal growth),
terminal value = terminal CF / (discount − terminal growth). Discount terminal value by
(1 + discount)^n. Sum projected and terminal present values. Divide equity value by the
explicit share count. Discount must be positive and strictly exceed terminal growth.

A nonpositive final cash flow makes this perpetual-growth model unavailable; proportional
growth alone cannot turn negative starting cash flow positive. Negative modeled equity
is preserved with a limitation warning, not silently floored to zero. Inputs and calculated
outputs have finite numerical bounds. Rates/cash flows must share nominal currency terms;
no automatic inflation, exchange-rate, tax, WACC, dilution or mid-year adjustment is made.
Market comparison = 100 × (value per share / dated reference price − 1). A reference price
is optional and client-supplied; an old reference is labeled, never presented as live.

## Scenarios and sensitivity

Bear/base/bull each carry complete independent assumptions, sharing method, currency,
valuation date and reference price. Labels do not imply ordering or probabilities.
Sensitivity grids contain at most 9 × 9 cells. Rows vary discount rate; columns vary either
constant forecast growth or terminal growth. Invalid combinations retain null values and
reasons. The explicitly selected base case is returned separately. Terminal present value
above 75% of total discounted operating/equity cash-flow value triggers a disclosure, not
a confidence score. The denominator discount minus terminal growth explains instability
near the mathematical boundary.

## Reverse DCF, multiples, dividends and margin of safety

Reverse DCF solves constant forecast growth using bounded bisection with fixed remaining
assumptions. It reports the search interval, price-unit residual, iteration count and
convergence. An unbracketed root or exhausted iteration budget is unavailable, not an
invented solution. This is model-implied growth, not observed investor consensus.

P/E scenarios multiply assumed positive EPS by a positive selected P/E; no extra division
by shares. EV/EBITDA scenarios multiply total positive EBITDA by the selected multiple,
then bridge enterprise to equity and divide by shares. Peer accounting, industry, leverage
and growth must be reviewed. A low multiple alone does not establish investment quality.
No forward estimates or consensus are manufactured.

The stable dividend model uses D[next] = D[current] × (1 + growth), value = D[next] /
(cost of equity − growth), requiring a positive current annual per-share dividend and
cost of equity above growth. Reported total dividends divided by an arbitrary current share
count is not substituted for a reliable annual dividend per share.

Margin-of-safety threshold = intrinsic value × (1 − desired discount). Actual discount
uses intrinsic value as denominator; percentage upside uses market price. Neither rescues
an unreliable valuation assumption. No output is a buy/sell recommendation.

Implementation checkpoints, actual tests and remaining integration work are recorded in
[the development handoff](research-development-handoff.md).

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

## December 19, 2026 snapshot validation

The [stored quote pilot](research-development-handoff.md#completed-yahoo-snapshot-pilot)
reconciled market capitalization and supported ratios independently to
same-response Yahoo regular-session price and sharesOutstanding plus
same-period SEC inputs. Shares have a retrieval context but no separately
dated share observation. Weighted-average diluted shares are ineligible.
Explicit historical cutoffs, expired profiles and profiles retrieved after
the analysis time cannot supply a current reference.

Price/earnings uses capitalization divided by parent net income for the
displayed supported twelve-month span. The quoted Yahoo P/E reproduces
price divided by its own trailing EPS. Those EPS values need not correspond
to the displayed fiscal years or to year-end outstanding shares. Price/book
uses SEC equity at the displayed end. Yahoo uses its own per-share book
figure. Check the fiscal period and price timestamp before comparing.

All monetary inputs below are USD billions. AAPL CFO less capex is
145.097 − 9.041 = 136.056. MSFT is 182.935 − 115.948 = 66.987.
NVDA annual net debt is −2.137. Simplified EV is 3,389.280 − 2.137 =
3,387.143. Operating EBITDA proxy is 130.387 + 2.843 = 133.230.
[Accounting limitations](fundamental-analysis.md#december-19-2026-stored-accounting-review)
still apply. The observed price is displayed separately. No FCFF, FCFE,
growth, discount rate or terminal assumptions are inferred.
