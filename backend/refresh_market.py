"""Closed sessions only. Validate the entire price batch before appending."""
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
import os
import re
from math import isclose, isfinite

from sqlalchemy import select

from backend.market_calendar import MARKET_TIMEZONE, market_state, year_schedule, session_bounds
from backend.market_history import derive
from backend.models import StockPrice, StockObservation
from backend.refresh_accounting import Stopped, decode, read, save

EQUITIES = ('AAPL', 'MSFT', 'NVDA')


def extra_equity():
    # One optional, operator-approved NASDAQ or NYSE stock. Never infer a listing.
    value = os.getenv('REFRESH_EXTRA_EQUITY', '')
    if not value:
        return None
    match = re.fullmatch(r'([A-Z]{1,5}):(NMS|NYQ):([A-Za-z0-9 .,&-]{1,80})', value)
    if not match or match[1] in {*EQUITIES, 'TSLA', 'AMZN', 'DEMO', 'SPY', 'QQQ'} or not match[3].strip():
        raise Stopped('Invalid additional stock')
    return match.groups()


def equities():
    configured = tuple(os.getenv('REFRESH_EQUITIES', ','.join(EQUITIES)).split(','))
    extra = extra_equity()
    allowed = {*EQUITIES, 'AMZN', 'TSLA'}
    if extra:
        allowed.add(extra[0])
    if not 1 <= len(configured) <= 5 or not set(configured) <= allowed or len(set(configured)) != len(configured):
        raise Stopped('Unsupported equity configuration')
    return configured


def listings():
    listing = {**dict.fromkeys(equities(), 'NMS'), 'SPY': 'PCX', 'QQQ': 'NMS'}
    if os.getenv('REFRESH_BENCHMARKS') == 'disabled':
        del listing['SPY'], listing['QQQ']
    extra = extra_equity()
    if extra and extra[0] in listing:
        listing[extra[0]] = extra[1]
    return listing


FIELDS = ('open', 'high', 'low', 'close', 'volume')


def valid_number(x):
    return type(x) in (int, float) and isfinite(x) and x > 0


def session_day(value):
    return datetime.fromtimestamp(value, MARKET_TIMEZONE).date()


def midnight(day):
    return int(datetime.combine(day, time.min, MARKET_TIMEZONE).timestamp())


def parse_chart(raw, ticker, start, end, previous, stored=None):
    chart = decode(raw)['chart']
    if chart.get('error') or len(chart['result']) != 1:
        raise Stopped('Chart unavailable')
    result = chart['result'][0]
    identity = dict(symbol=ticker, exchangeName=listings()[ticker], currency='USD',
                    instrumentType='EQUITY' if ticker in equities() else 'ETF',
                    exchangeTimezoneName=str(MARKET_TIMEZONE))
    for k, expected in identity.items():
        actual = result['meta'].get(k)
        if actual != expected:
            value = actual if isinstance(actual, str) and re.fullmatch(r'[A-Za-z0-9._/-]{1,40}',actual) else 'unknown'
            raise Stopped(f'Listing mismatch: {k} expected {expected}, received {value}')
    days = [d.date() for year in range(start.year, end.year+1) for d in year_schedule(year).index
            if start <= d.date() <= end]
    expected = days
    days = [session_day(t) for t in result['timestamp']]
    if not days or sorted(set(days)) != days or not set(days) <= set(expected):
        raise Stopped('Duplicate or unexpected trading session')
    stored = stored or ({start: previous} if previous else {})
    issues = [f'{d}: missing session' for d in expected if d not in days]
    gaps = set(expected) - set(days) - stored.keys()
    quote, = result['indicators']['quote']
    adjustments, = result['indicators']['adjclose']
    adjusted = adjustments['adjclose']
    if any(len(a) != len(days) for a in [adjusted, *(quote[k] for k in FIELDS)]):
        raise Stopped('Incomplete chart')
    rows = []
    for i, day in enumerate(days):
        o, h, low, close, volume = values = [quote[k][i] for k in FIELDS]
        invalid = [field + ' missing or invalid'
                   for field, value in zip((*FIELDS, 'adjusted close'), (*values, adjusted[i]))
                   if not valid_number(value)]
        if not invalid and int(volume) != volume:
            invalid.append('fractional volume')
        if not invalid and not low <= min(o, close) <= max(o, close) <= h:
            invalid.append('inconsistent high or low')
        if invalid:
            issues.append(f'Invalid OHLCV on {day}: ' + ', '.join(invalid))
            if day not in stored:
                gaps.add(day)
            continue
        if day in stored:
            old = stored[day]
            if any(not isclose(old[k], v, rel_tol=1e-7, abs_tol=1e-7)
                   for k, v in zip(FIELDS[:-1], values)):
                raise Stopped(f'Overlap changed on {day}. Review price basis')
            if volume != old['volume']:
                issues.append(f"Overlap changed on {day}: volume {volume}, kept {old['volume']}")
            continue
        rows.append(dict(ticker=ticker, date=datetime.combine(day, time.min), **dict(zip(FIELDS, values))))
    if not rows:
        raise Stopped(' / '.join(issues) or 'No new sessions')
    actions = []
    for kind, entries in result.get('events', {}).items():
        if kind not in ('dividends', 'splits', 'capitalGains'):
            raise Stopped('Unknown corporate action')
        for event in entries.values():
            day = session_day(event['date'])
            keys = ('numerator', 'denominator') if kind == 'splits' else ('amount',)
            if day not in days or not all(valid_number(event[k]) for k in keys):
                raise Stopped('Invalid corporate action')
            if previous and kind == 'splits' and day > start:
                raise Stopped('Split requires basis review')
            actions.append(dict(kind=kind, day=day.isoformat(), **{k: event[k] for k in keys}))
    # Keep adjusted values and event provenance separate from split-basis OHLC.
    return rows, dict(identity=identity, actions=actions, issues=issues,
                      retry_from=str(start) if gaps else None, adjusted=dict(zip(map(str, days), adjusted)),
                      sha256=sha256(raw).hexdigest(), provider='yahoo', first=str(start), last=str(end))


def prices(meter, progress):
    now = meter.clock()
    end = date.fromisoformat(market_state(now - timedelta(minutes=30))['latest_completed_session'])
    pending = {}
    extra = extra_equity()
    new_entry = None
    if extra and extra[0] in equities():
        from backend.models import WatchlistEntry
        from backend.universe import limit
        with meter.engine.connect() as c:
            watch = dict(c.execute(select(WatchlistEntry.ticker, WatchlistEntry.active)).all())
        if not watch or watch.get(extra[0]) is False:
            raise Stopped('Additional stock requires an initialized watchlist and cannot reactivate a removal')
        if extra[0] not in watch:
            if sum(watch.values()) >= limit():
                raise Stopped('Watchlist full')
            new_entry = dict(ticker=extra[0], name=extra[2], active=True)
    failures = []
    for ticker in listings():
        progress('prices', ticker)
        with meter.engine.connect() as c:
            history = [dict(r) for r in c.execute(select(StockPrice.__table__).where(
                StockPrice.ticker == ticker).order_by(StockPrice.date.desc()).limit(400)).mappings()]
            verified = read(c, ['listing', ticker])
        previous = history[0] if history else None
        if (not previous and ticker in EQUITIES) or (previous and ticker not in equities() and
                (verified.get('exchangeName') != listings()[ticker] or verified.get('currency') != 'USD'
                 or verified.get('through') != str(previous['date'].date()))):
            raise Stopped('Unexpected price baseline')
        if new_entry and new_entry['ticker'] == ticker and previous and not verified:
            raise Stopped('Review existing history before adding this stock')
        start = previous['date'].date() if previous else end - timedelta(days=89)
        if verified.get('retry_from'):
            start = date.fromisoformat(verified['retry_from'])
        if not 0 <= (end-start).days <= (366 if ticker in ('AMZN', 'TSLA') else 90):
            raise Stopped('Outside incremental window')
        meter.logical('prices', hit=start == end)
        if start == end:
            continue
        url = 'https://query1.finance.yahoo.com/v8/finance/chart/' + ticker
        raw = meter.get('prices', url, params=dict(period1=midnight(start),
                        period2=midnight(end+timedelta(days=1)), interval='1d',
                        events='div,splits,capitalGains', includeAdjustedClose='true'))
        observed = meter.clock()
        try:
            rows, proof = parse_chart(raw, ticker, start, end, previous,
                                      {r['date'].date(): r for r in history})
        except (Stopped, ValueError, KeyError, IndexError, TypeError, OverflowError, AttributeError) as exc:
            reason = str(exc) if isinstance(exc, Stopped) else 'Malformed chart'
            failures.append(ticker + ' ' + reason)
            with meter.engine.begin() as c:
                save(c, ['chart-review', ticker, sha256(raw).hexdigest()],
                     dict(received=observed.isoformat(), reason=reason))
            continue
        proof.update(received=observed.isoformat(), url=url)
        derive(history + rows)
        pending[ticker] = rows, proof, observed
    with meter.engine.begin() as c:
        meter.check(c)
        if new_entry and new_entry['ticker'] in pending:
            c.execute(WatchlistEntry.__table__.insert(), new_entry)
        for ticker, (rows, proof, observed) in pending.items():
            c.execute(StockPrice.__table__.insert(), rows)
            c.execute(StockObservation.__table__.insert(), [
                dict(ticker=ticker, date=r['date'], observed_at=observed) for r in rows])
            save(c, ['chart', ticker, str(end)], proof)
            through = max([rows[-1]['date'].date(), date.fromisoformat(
                read(c, ['listing', ticker]).get('through', proof['first']))])
            save(c, ['listing', ticker], dict(proof['identity'], through=str(through),
                                             retry_from=proof['retry_from']))
            if proof['issues']:
                save(c, ['chart-review', ticker, proof['sha256']], proof)
    if failures and not pending:
        raise Stopped(' / '.join(failures))
    issues = failures + [t + ' ' + issue for t, (_, proof, _) in pending.items() for issue in proof['issues']]
    return dict(through=min((str(v[0][-1]['date'].date()) for v in pending.values()), default=str(end)),
                issues=issues, added=sum(len(x[0]) for x in pending.values()))


def snapshot(meter, ticker, cookies):
    # Yahoo requires a cookie and crumb. Neither is persisted or logged.
    if not cookies:
        meter.get('snapshots', 'https://fc.yahoo.com/', cookies=cookies)
        if not cookies:
            raise Stopped('Quote cookie unavailable')
        token = meter.get('snapshots', 'https://query1.finance.yahoo.com/v1/test/getcrumb', cookies=cookies)
        if not 1 <= len(token) <= 128 or b'<' in token or b' ' in token:
            raise Stopped('Quote token unavailable')
        cookies.crumb = token.decode('ascii')
    url = 'https://query1.finance.yahoo.com/v7/finance/quote'
    result = decode(meter.get('snapshots', url, cookies=cookies,
                             params={'symbols': ticker, 'crumb': cookies.crumb}))['quoteResponse']
    row, = result['result']
    stamp = meter.clock()
    quote = datetime.fromtimestamp(row['regularMarketTime'], timezone.utc)
    bounds = session_bounds(session_day(row['regularMarketTime']).isoformat())
    if (result.get('error') or row['symbol'] != ticker or row['quoteType'] != 'EQUITY'
            or row['currency'] != 'USD' or row['exchange'] != listings()[ticker]
            or not valid_number(row['regularMarketPrice']) or not valid_number(row['sharesOutstanding'])
            or int(row['sharesOutstanding']) != row['sharesOutstanding']
            or not timedelta() <= stamp - quote <= timedelta(days=7)
            or not bounds or not bounds[0] <= quote <= bounds[1]+timedelta(minutes=15)):
        raise Stopped('Invalid current quote')
    return {'quote_utc': quote.isoformat(), 'shares_context': 'Shares reported in the same Yahoo quote.',
            **{k: row.get(k) for k in ('symbol', 'quoteType', 'currency', 'exchange', 'regularMarketTime',
                                      'regularMarketPrice', 'sharesOutstanding', 'shortName')},
            'retrieved_at': stamp.isoformat(), 'source': url, 'provider': 'yahoo', 'historical': False}
