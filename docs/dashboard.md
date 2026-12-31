# Using Market Observatory

The [fictional demo](fictional-public-demo.md) opens on Overview. Search by
ticker or full company name and confirm the selection. The price is the last
stored close for that ticker. Reporting dates and price dates can differ.
A blank history or missing metric is unavailable. No score or trade is implied.

## From a price move to evidence

1. Choose a chart range. The short ranges use 21, 63, 126 and 252 stored
   sessions. All uses the loaded history. Focus the graph and use the arrow
   keys or Home and End. Price returns exclude dividends.
2. Open a row in **Research at a glance**. In Technical Analysis, expand
   overlays for pivots, zones or pattern boundaries. Focus a candle and use
   left and right arrows to move through sessions. The chart guide explains
   indicator warm-up. The structure table distinguishes observation and
   confirmation dates.
3. In **Fundamental Analysis**, review growth, profitability, cash flow and valuation. Select annual,
   quarterly or trailing 12 months. Expand definitions or supporting filings
   for calculations and source records. Search SEC excerpts in **Business and Risks**.
   **News** lists recent company headlines with dates, excerpts and links.
   Expand headline tone for 7, 30 or 90 days of coverage. News Behind the Move
   uses a specific session and its own cutoff.
4. Use **Ask AI** on Overview for a short, automatically routed answer.
   Open **Settings → Advanced Tools → AI Research Terminal** for more control. Quick overview collapses the analytical
   sections. Detailed research opens them. Switching presentation after
   completion makes no model request. Select a numbered source to focus its
   evidence card. Developer details retain identifiers and exact values.
   Review limitations, especially when the result is partial.
5. In **Valuation**, enter cash flows and rates explicitly. The hypothetical
   example uses decimal rates. FCFF uses WACC and the four bridge amounts.
   FCFE uses cost of equity. Use the calculation controls below the DCF for
   scenarios, sensitivity, reverse DCF, multiples, dividends and margin of safety.

## What follows a company change

| Action | Effect |
| --- | --- |
| Header or single-company selector | Synchronizes available company fields and single-company research. Prior results remain labeled with their own evidence. |
| Multiple research companies | Stays independent of the header. Review selected companies before running. |
| Compare | Keeps its own companies, currency, period and cutoff. Add another company if fewer than two are selected. |
| Overview quick question | Uses the current company with automatic routing and default settings. Advanced form selections stay separate. |
| Screener transfer | Sets the destination company and screen cutoff. Research also uses the selected screen domains. Compare adds to its set, up to four. |
| Valuation transfer | Attaches the current explicit inputs and valuation date to the next submission. Changing companies clears the attachment. Input fields remain available for review. |
| Historical research | Applies the requested cutoff to the detail view. Latest Overview summaries exclude historical queries. Stored price revisions can still affect historical results. |
| Portfolio | Keeps the selected account. Public mode offers only a fictional sample. Private transactions require preview and confirmation. |

Wide statements, comparisons and risk tables can scroll within their panels.
Use Tab to reach controls and Enter or Space to open a disclosure. Private keys
are entered in Settings for the current page session. Do not put keys in URLs.

## Populated Chromium review

[Original](ux-review/before/contact.jpg) · [December 11 intermediate](ux-review/after/desktop-overview.png) · [Desktop](ux-review/verified/desktop.jpg) · [Laptop](ux-review/verified/laptop.jpg) · [Mobile](ux-review/verified/mobile.jpg)

The verified gallery contains 12 routes and six additional result views per size.
To recreate it, use an isolated fictional instance after the public rate window.

```bash
NODE_PATH=/tmp/market-browser/node_modules TEST_BASE_URL=http://127.0.0.1:18002 node scripts/capture_observatory.cjs verified
```
