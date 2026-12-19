"""Audit the approved market stage without persisting cookies, URLs or credentials."""
import json
from datetime import datetime, timezone
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import yfinance as yf
from curl_cffi.requests import Session
from sqlalchemy import select

from backend.market_calendar import year_schedule, market_state
from backend.models import StockPrice
from scripts.fetch_data import fetch_ticker_data, add_indicators, upsert_to_postgres


class MarketSession(Session):
    """Sequential pilot only. One dispatch per attempt, including cookie and crumb."""
    def __init__(self):
        super().__init__(impersonate='chrome', retry=0)
        self.attempts = []
        self.ticker = None
        self.stopped = False

    def request(self, method, url, **kwargs):
        parsed = urlsplit(url)
        cookie = parsed.hostname == 'fc.yahoo.com' and parsed.path in ('', '/')
        api = parsed.hostname in ('query1.finance.yahoo.com', 'query2.finance.yahoo.com')
        chart = parsed.path == '/v8/finance/chart/' + self.ticker
        crumb = parsed.path == '/v1/test/getcrumb'
        if (self.stopped or len(self.attempts) >= 15 or method.upper() != 'GET'
                or parsed.scheme != 'https' or not (cookie or api and (chart or crumb))):
            self.stopped = True
            raise RuntimeError('Pilot request outside approved transport scope')
        entry = dict(ticker=self.ticker, kind='cookie' if cookie else 'crumb' if crumb else 'chart',
                     at=datetime.now(timezone.utc).isoformat(), status='transport_error')
        self.attempts.append(entry)
        kwargs.update(allow_redirects=False, timeout=10)
        try:
            response = super().request(method, url, **kwargs)
            entry['status'] = response.status_code
            if response.status_code != 200 and not (cookie and response.status_code == 404):
                raise RuntimeError('Yahoo returned an unexpected status')
            if chart:
                meta = response.json()['chart']['result'][0]['meta']
                if meta['symbol'] != self.ticker or meta['currency'] != 'USD':
                    raise RuntimeError('Unexpected chart identity')
            return response
        except Exception:
            self.stopped = True
            raise


def inspect_download(frame):
    dates = pd.DatetimeIndex(frame.index)
    if dates.empty or dates.has_duplicates or not dates.is_monotonic_increasing or dates.hasnans:
        raise ValueError('Empty, duplicated or unordered sessions')
    schedule = pd.concat([year_schedule(y) for y in range(dates[0].year, dates[-1].year+1)])
    expected = schedule.loc[dates[0]:dates[-1]].index
    if len(dates.difference(expected)):
        raise ValueError('Non-trading date')
    fields = ['Adj Close', 'Dividends', 'Stock Splits']
    if 'Capital Gains' in frame:
        fields.append('Capital Gains')
    values = frame[fields].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values[:, 0] <= 0).any() or (values[:, 1:] < 0).any():
        raise ValueError('Invalid adjustment or action metadata')
    return dict(downloaded_rows=len(frame), first=str(dates[0].date()), last=str(dates[-1].date()),
                missing_sessions=expected.difference(dates).strftime('%Y-%m-%d').tolist(),
                adjusted_close=dict(zip(dates.strftime('%Y-%m-%d'), values[:, 0].tolist())),
                actions={key: {str(day.date()): float(v) for day, v in frame[key].items() if v}
                         for key in fields[1:]})


def run_market(engine, symbols, output):
    with output.open('x') as stream, MarketSession() as session:
        results = []
        evidence = dict(stage='market', results=results, attempts=session.attempts,
                        review_status='operator review pending', status='incomplete')
        try:
            for ticker in symbols:
                session.ticker = ticker
                item = dict(ticker=ticker, status='pending', logical_requests=0)
                results.append(item)

                def download(symbol, **kwargs):
                    if item['logical_requests'] or symbol != ticker:
                        raise RuntimeError('Additional full-history request requires separate approval')
                    item.update(logical_requests=1, window=kwargs.get('start', kwargs.get('period')))
                    frame = yf.download(symbol, session=session, **kwargs)
                    if session.stopped or frame.empty:
                        raise RuntimeError('Yahoo transport stopped or no observations')
                    if isinstance(frame.columns, pd.MultiIndex):
                        if set(frame.columns.get_level_values(1)) != {symbol}:
                            raise ValueError('Unexpected symbol')
                        frame.columns = frame.columns.get_level_values(0)
                    item.update(inspect_download(frame))
                    return frame

                history = fetch_ticker_data(ticker, downloader=download)
                if item['missing_sessions']:
                    raise ValueError('Missing sessions in returned window')
                processed = add_indicators(history)
                writes = processed.loc[~processed['Context Only']] if 'Context Only' in processed else processed
                upsert_to_postgres(processed, target_engine=engine)
                with engine.connect() as conn:
                    stored = conn.execute(select(StockPrice.date).where(StockPrice.ticker == ticker)).scalars().all()
                if len(stored) != len(set(stored)) or set(stored) != set(history.Date):
                    raise RuntimeError('Unexpected stored coverage')
                item.update(status='stored', stored_rows=len(stored), written_rows=len(writes),
                            latest_completed=market_state()['latest_completed_session'])
            evidence['verification'] = verify_stored(engine)
            evidence['status'] = 'stored'
        except Exception as exc:
            evidence['error_type'] = type(exc).__name__
            raise
        finally:
            evidence.update(physical_attempts=len(session.attempts),
                            logical_requests=sum(r['logical_requests'] for r in results))
            json.dump(evidence, stream, indent=2)
            print('Market pilot:', evidence['status'], evidence['logical_requests'], 'logical,',
                  evidence['physical_attempts'], 'transport attempts')

def verify_stored(engine):
    """Read-only checks using independent scalar calculations on completed closes."""
    from math import isclose, sqrt
    from statistics import mean, stdev, covariance, variance
    from backend import technical, quantitative, screening
    from backend.market_calendar import session_close
    from backend.models import StockObservation
    from scripts.approved_pilot import SYMBOLS

    def check(condition, label):
        if not condition:
            raise ValueError(label)

    def compare(actual, expected, label):
        check(actual is not None and isclose(actual, expected, abs_tol=1e-8), label)

    closed = market_state()['latest_completed_session']
    prices = {}
    with engine.connect() as conn:
        for ticker in [*SYMBOLS, 'SPY', 'QQQ']:
            rows = conn.execute(select(StockPrice.date, StockPrice.close, StockObservation.observed_at)
                .outerjoin(StockObservation, (StockPrice.date == StockObservation.date) &
                           (StockPrice.ticker == StockObservation.ticker))
                .where(StockPrice.ticker == ticker, StockPrice.date <= pd.Timestamp(closed))
                .order_by(StockPrice.date)).all()
            check(len(rows) >= 61, ticker+' insufficient history')
            dates = [r.date for r in rows]
            check(dates[-1].date().isoformat() == closed, ticker+' stale endpoint')
            check(all(r.observed_at and r.observed_at >= session_close(r.date.date().isoformat())
                      for r in rows), ticker+' provisional observation')
            sessions = pd.concat([year_schedule(y) for y in range(dates[0].year, dates[-1].year+1)])
            check(dates == list(sessions.loc[dates[0]:dates[-1]].index), ticker+' session mismatch')
            prices[ticker] = [r.close for r in rows]

    def daily(values):
        return [b/a-1 for a,b in zip(values[-61:-1], values[-60:])]

    def total(values):
        return 100*(values[-1]/values[-22]-1)

    checks = {}
    cutoff = session_close(closed)
    for benchmark in ['SPY','QQQ']:
        report = quantitative.report(engine, benchmark, as_of=closed)
        check({r['ticker'] for r in report['stocks']} == set(SYMBOLS), 'unexpected universe')
        for row in report['stocks']:
            ticker = row['ticker']
            p, b = prices[ticker], prices[benchmark]
            r, br = daily(p), daily(b)
            period = p[-22:]
            reference = dict(cumulative_return_pct=total(p), relative_return_pp=total(p)-total(b),
                beta=covariance(r,br)/variance(br), annualized_volatility_pct=stdev(r)*sqrt(252)*100,
                sharpe_zero_rf=mean(r)/stdev(r)*sqrt(252),
                max_drawdown_pct=min(100*(v/max(period[:i+1])-1) for i,v in enumerate(period)))
            for key,value in reference.items():
                compare(row[key],value,ticker+' '+key)
            checks.setdefault(ticker,{})[benchmark] = reference

    screen = screening.search(engine, screening.ScreenRequest(cutoff=cutoff,columns=['technical.rsi_14']))
    check({row['ticker'] for row in screen['rows']} == set(SYMBOLS),'screen coverage')
    for row in screen['rows']:
        ticker = row['ticker']
        report = technical.report(engine,ticker,cutoff=cutoff)
        latest = report['latest']
        compare(latest['sma_50'],mean(prices[ticker][-50:]),ticker+' SMA')
        compare(row['values']['technical.rsi_14']['value'],latest['rsi_14'],ticker+' RSI screen')
        prior = technical.report(engine,ticker,cutoff=cutoff-pd.Timedelta(seconds=1))
        check(prior['latest']['date'] == report['series'][-2]['date'],ticker+' cutoff')
        structure = prior['analysis']
        check(all(p['confirmable_date'] < closed for p in structure['pivots']),ticker+' pivot cutoff')
        check(all(p['candidate_date'] < closed and (p.get('confirmation_date') or '') < closed
                  for p in structure['patterns']),ticker+' pattern cutoff')
        checks[ticker]['technical'] = dict(date=latest['date'], sma_50=latest['sma_50'],
            rsi_14=latest['rsi_14'], trend=report['analysis']['trend_structure'],
            patterns=len(report['analysis']['patterns']),pivots=len(report['analysis']['pivots']))
    return checks
