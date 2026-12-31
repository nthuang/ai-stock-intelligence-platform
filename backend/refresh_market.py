"""Closed sessions only. Validate the entire price batch before appending."""
from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256
from math import isclose, isfinite

from sqlalchemy import select

from backend.market_calendar import MARKET_TIMEZONE, market_state, year_schedule, session_bounds
from backend.market_history import derive
from backend.models import StockPrice, StockObservation
from backend.refresh_accounting import Stopped, decode, read, save

EQUITIES = ('AAPL', 'MSFT', 'NVDA')
LISTINGS = {**dict.fromkeys(EQUITIES, 'NMS'), 'SPY': 'PCX', 'QQQ': 'NMS'}
FIELDS = ('open', 'high', 'low', 'close', 'volume')


def valid_number(x):
    return type(x) in (int, float) and isfinite(x) and x > 0


def session_day(value):
    return datetime.fromtimestamp(value, MARKET_TIMEZONE).date()


def midnight(day):
    return int(datetime.combine(day, time.min, MARKET_TIMEZONE).timestamp())


def parse_chart(raw, ticker, start, end, previous):
    chart = decode(raw)['chart']
    if chart.get('error') or len(chart['result']) != 1:
        raise Stopped('Chart unavailable')
    result = chart['result'][0]
    identity = dict(symbol=ticker, exchangeName=LISTINGS[ticker], currency='USD',
                    instrumentType='EQUITY' if ticker in EQUITIES else 'ETF',
                    exchangeTimezoneName=str(MARKET_TIMEZONE))
    if any(result['meta'].get(k) != v for k, v in identity.items()):
        raise Stopped('Listing, instrument, timezone or currency mismatch')
    days = [d.date() for year in range(start.year, end.year+1) for d in year_schedule(year).index
            if start <= d.date() <= end]
    if not days or [session_day(t) for t in result['timestamp']] != days:
        raise Stopped('Missing, duplicate or unexpected trading session')
    quote, = result['indicators']['quote']
    adjustments, = result['indicators']['adjclose']
    adjusted = adjustments['adjclose']
    if any(len(a) != len(days) for a in [adjusted, *(quote[k] for k in FIELDS)]):
        raise Stopped('Incomplete chart')
    rows = []
    for i, day in enumerate(days):
        o, h, low, close, volume = values = [quote[k][i] for k in FIELDS]
        if (not all(map(valid_number, [*values, adjusted[i]])) or int(volume) != volume
                or not low <= min(o, close) <= max(o, close) <= h):
            raise Stopped('Invalid OHLCV')
        rows.append(dict(ticker=ticker, date=datetime.combine(day, time.min), **dict(zip(FIELDS, values))))
    if previous:
        if any(not isclose(previous[k], rows[0][k], rel_tol=1e-7, abs_tol=1e-7 if k != 'volume' else 0)
               for k in FIELDS) or rows[0]['volume'] != previous['volume']:
            raise Stopped('Overlap changed. Review required')
        rows.pop(0)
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
    return rows, dict(identity=identity, actions=actions, adjusted=dict(zip(map(str, days), adjusted)),
                      sha256=sha256(raw).hexdigest(), provider='yahoo', first=str(start), last=str(end))


def prices(meter, progress):
    now = meter.clock()
    end = date.fromisoformat(market_state(now - timedelta(minutes=30))['latest_completed_session'])
    pending = {}
    for ticker in LISTINGS:
        progress('prices', ticker)
        with meter.engine.connect() as c:
            history = [dict(r) for r in c.execute(select(StockPrice.__table__).where(
                StockPrice.ticker == ticker).order_by(StockPrice.date.desc()).limit(30)).mappings()]
            verified = read(c, ['listing', ticker])
        previous = history[0] if history else None
        if not previous and ticker in EQUITIES or previous and ticker not in EQUITIES and not verified:
            raise Stopped('Unexpected price baseline')
        start = previous['date'].date() if previous else end - timedelta(days=89)
        if not 0 <= (end-start).days <= 90:
            raise Stopped('Outside incremental window')
        meter.logical('prices', hit=start == end)
        if start == end:
            continue
        url = 'https://query1.finance.yahoo.com/v8/finance/chart/' + ticker
        raw = meter.get('prices', url, params=dict(period1=midnight(start),
                        period2=midnight(end+timedelta(days=1)), interval='1d',
                        events='div,splits,capitalGains', includeAdjustedClose='true'))
        observed = meter.clock()
        rows, proof = parse_chart(raw, ticker, start, end, previous)
        proof.update(received=observed.isoformat(), url=url)
        derive(history + rows)
        pending[ticker] = rows, proof, observed
    with meter.engine.begin() as c:
        meter.check(c)
        for ticker, (rows, proof, observed) in pending.items():
            c.execute(StockPrice.__table__.insert(), rows)
            c.execute(StockObservation.__table__.insert(), [
                dict(ticker=ticker, date=r['date'], observed_at=observed) for r in rows])
            save(c, ['chart', ticker, str(end)], proof)
            save(c, ['listing', ticker], dict(proof['identity'], through=str(end)))
    return dict(through=str(end), added=sum(len(x[0]) for x in pending.values()))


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
            or row['currency'] != 'USD' or row['exchange'] != LISTINGS[ticker]
            or not valid_number(row['regularMarketPrice']) or not valid_number(row['sharesOutstanding'])
            or int(row['sharesOutstanding']) != row['sharesOutstanding']
            or not timedelta() <= stamp - quote <= timedelta(days=7)
            or not bounds or not bounds[0] <= quote <= bounds[1]+timedelta(minutes=15)):
        raise Stopped('Invalid current quote')
    return {**{k: row.get(k) for k in ('symbol', 'quoteType', 'currency', 'exchange', 'regularMarketTime',
                                      'regularMarketPrice', 'sharesOutstanding', 'shortName')},
            'retrieved_at': stamp.isoformat(), 'source': url, 'provider': 'yahoo', 'historical': False}
