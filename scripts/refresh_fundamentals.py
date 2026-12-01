"""Explicit daily/on-demand fundamentals job, never part of price polling."""
import argparse
import json
from backend.db import engine
from backend.migrations import require_current
from backend.financial_ingestion import refresh_company, refresh_market_snapshot
from backend.universe import names


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ticker', help='One monitored equity; omit for the watchlist')
    parser.add_argument('--with-yahoo', action='store_true', help='Also cache optional current Yahoo profile/quote')
    args = parser.parse_args()
    require_current(engine)
    monitored = names(engine)
    tickers = [args.ticker.upper()] if args.ticker else list(monitored)
    if any(ticker not in monitored for ticker in tickers):
        parser.error('Only monitored equities are supported')
    failed = False
    for ticker in tickers:
        result = refresh_company(engine, ticker)
        if args.with_yahoo:
            result['yahoo'] = refresh_market_snapshot(engine, ticker)
        print(json.dumps({'ticker': ticker, **result}))
        failures = {'provider_error', 'configuration_required', 'rate_limited', 'busy'}
        failed = failed or result['status'] in failures or result.get('yahoo', {}).get('status') in failures
    return 1 if failed else 0


if __name__ == '__main__':
    raise SystemExit(main())
