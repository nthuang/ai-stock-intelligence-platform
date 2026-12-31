# Financial methodology

## Which date answers the question?

| Evidence | Economic date | Additional constraint |
| --- | --- | --- |
| Price | Exchange trading session | A strict historical observation also needs a known observation time within the cutoff. |
| Financial fact | Fiscal instant or duration | Respect filing acceptance, conservative availability, revision and unit. |
| News | Publication time | Strict history also requires first observation by the cutoff. A later collection cannot establish earlier knowledge. |
| Filing passage | Filing period and accession | Require eligible filing and corpus membership before ranking. |

A retrospective view of today's stored history is different from a point-in-time reconstruction. Revisions, missing timestamps and current watchlist membership limit historical claims. Never infer a timestamp from a trading date or convert missing evidence into a zero.

## Prices and risk

[Technical indicators](../backend/technical.py) use ordered bars and trailing windows. Short histories can lack a 200-session moving average. A pivot becomes knowable only when its confirmation window closes. RSI and pattern boundaries describe past prices, without a calibrated probability of a future move.

Use the same series basis and common sessions for comparisons. A raw close, a split-adjusted series and a dividend-adjusted series are not interchangeable. Check currency, instrument and listing metadata first. Simple return is end price divided by start price minus one. Drawdown compares a value with its running peak. Beta divides covariance with the benchmark by benchmark variance and requires valid paired returns and nonzero variance. See [quantitative calculations](../backend/quantitative.py).

## Statements and valuation

[Financial ingestion](../backend/financial_ingestion.py) retains fact identity and filing context. Instantaneous balance sheet values and period flows have different meanings. Compare like periods, inspect amendments and avoid adding overlapping year-to-date values. A trailing year needs compatible coverage. Review the period displayed alongside each metric.

- Net margin divides net income by revenue. Free cash flow subtracts capital expenditure from operating cash flow using the expenditure sign convention.
- Market capitalization requires compatible price and shares. Price-to-earnings, price-to-sales and price-to-book also require suitable denominators. Earnings and free-cash-flow yields relate the corresponding earnings or cash flow to equity value.
- Enterprise value requires supported balance sheet inputs. Missing debt or cash is unknown. A stale snapshot is not a current valuation.
- Discounted cash flow is a scenario driven by explicit assumptions. Screen matches and hypothetical portfolio results are descriptive.

The [evaluation guide](evaluation.md) explains the frozen historical experiment and why its return is not a performance forecast.
