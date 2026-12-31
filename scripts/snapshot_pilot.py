"""Single-use Yahoo equity snapshot stage. No yfinance enrichment or chart calls."""
from datetime import datetime, timedelta, timezone
import json
import math
import os
import time

from curl_cffi import CurlOpt
from curl_cffi.requests import Session
from sqlalchemy import select, text

from backend.financial_data import digest
from backend.financial_ingestion import upsert
from backend.market_calendar import MARKET_TIMEZONE, session_bounds
from backend.models import FinancialBudget, FinancialCache
from backend.news_cache import exclusive

SYMBOLS = ('AAPL', 'MSFT', 'NVDA')
CORPUS = 'a78184f610a9659fb370805a3590089e5e494ef41170009f0e107341a18aaed9'
HTTP = 'snapshot-v1:http'
LOGICAL = 'snapshot-v1:profiles'
URLS = {'cookie': 'https://fc.yahoo.com/',
        'crumb': 'https://query1.finance.yahoo.com/v1/test/getcrumb',
        'quote': 'https://query1.finance.yahoo.com/v7/finance/quote'}
FIELDS = ('symbol shortName quoteType currency regularMarketPrice regularMarketTime '
          'sharesOutstanding marketCap exchange fullExchangeName exchangeTimezoneName '
          'marketState exchangeDataDelayedBy trailingPE priceToBook epsTrailingTwelveMonths '
          'bookValue priceToSalesTrailing12Months enterpriseValue enterpriseToEbitda '
          'enterpriseToRevenue').split()


def now():
    return datetime.now(timezone.utc)


def verify_target(c):
    identity = c.execute(text("""select current_database(), current_setting('port'),
        inet_server_addr(), current_schema(),
        (select count(*) from stock_prices), (select count(*) from financial_observations),
        (select count(*) from financial_filings), (select count(*) from sec_corpus_v3.sec_documents),
        (select count(*) from sec_corpus_v3.sec_document_sections),
        (select count(*) from sec_corpus_v3.sec_document_chunks),
        (select count(*) from financial_rag_v3.sec_chunk_embeddings),
        (select count(*) from financial_rag_v3.corpus_members where corpus_id=:id),
        (select id from financial_rag_v3.corpus_versions where complete)"""), {'id': CORPUS}).one()
    # Keep the original fail-closed target check without publishing local connection details.
    expected_target = '0288d872d9fdf94db675c6c5f4abd891c3678678cc41adf5f009304f5b436d7c'
    if digest(list(identity[:2])) != expected_target or tuple(identity[2:]) != (
            None, 'public', 2505, 10102, 210, 6, 106, 930, 930, 930, CORPUS):
        raise RuntimeError('Unexpected pilot or source state')


def count(c, key):
    return c.scalar(select(FinancialBudget.requests).where(FinancialBudget.key == key)) or 0


def reserve(c, limits):
    rows = []
    for key, limit in limits.items():
        used = count(c, key)
        if used >= limit:
            raise RuntimeError('Persistent budget exhausted')
        rows.append(dict(key=key, requests=used + 1, last_request=time.time()))
    upsert(c, FinancialBudget.__table__, rows, ['key'])
    c.commit()  # An interrupted dispatch stays charged.


def validate(row, ticker, stamp):
    if (row.get('symbol') != ticker or row.get('quoteType') != 'EQUITY'
            or row.get('currency') != 'USD' or row.get('exchange') not in ('NMS', 'NGM', 'NCM')
            or row.get('exchangeTimezoneName') != str(MARKET_TIMEZONE)):
        raise ValueError('Unexpected identity, listing or currency')
    for key in ('regularMarketPrice', 'sharesOutstanding', 'regularMarketTime'):
        x = row.get(key)
        if type(x) not in (int, float) or not math.isfinite(x) or x <= 0:
            raise ValueError('Incomplete or invalid synchronized fields')
    if int(row['sharesOutstanding']) != row['sharesOutstanding']:
        raise ValueError('Fractional share count')
    quote = datetime.fromtimestamp(row['regularMarketTime'], timezone.utc)
    bounds = session_bounds(quote.astimezone(MARKET_TIMEZONE).date().isoformat())
    if not timedelta() <= stamp - quote <= timedelta(days=7) or not bounds or not bounds[0] <= quote <= bounds[1] + timedelta(minutes=15):
        raise ValueError('Stale, future or non-session price')
    cap = row.get('marketCap')
    if cap is not None and (type(cap) not in (float, int) or not math.isclose(
            cap, row['regularMarketPrice'] * row['sharesOutstanding'], rel_tol=.005)):
        raise ValueError('Provider capitalization differs by more than 0.5%')
    return dict(row, provider='yahoo', source=URLS['quote'], historical=False,
                retrieved_at=stamp.isoformat(), quote_utc=quote.isoformat(),
                shares_context='sharesOutstanding in same Yahoo quote. Separate effective date unavailable.')


def collect(c, session, audit):
    if count(c, HTTP) or count(c, LOGICAL):
        raise RuntimeError('Snapshot authorization already used')
    day = now().strftime('yahoo:%Y-%m-%d')
    if count(c, day) + len(SYMBOLS) > 20:
        raise RuntimeError('Insufficient daily profile budget')
    cache = FinancialCache.__table__
    plan = []
    for ticker in SYMBOLS:
        key = digest(['yahoo-current', ticker])
        expiry = c.scalar(select(cache.c.expires_at).where(cache.c.key == key))
        if expiry and expiry > now().timestamp():
            raise RuntimeError('Unexpired snapshot already present')
        plan.append((ticker, key))

    def get(kind, symbol, params=None):
        if now().strftime('yahoo:%Y-%m-%d') != day:
            raise RuntimeError('UTC day changed')
        reserve(c, {HTTP: 15})
        entry = dict(kind=kind, ticker=symbol, at=now().isoformat(), status='transport_error')
        audit['attempts'].append(entry)
        response = session.get(URLS[kind], params=params, allow_redirects=False, timeout=10)
        entry['status'] = response.status_code
        if response.status_code != 200 and not (kind == 'cookie' and response.status_code == 404):
            raise RuntimeError('Unexpected HTTP status')
        return response

    crumb = None
    for ticker, key in plan:
        reserve(c, {LOGICAL: 3, day: 20})
        item = dict(ticker=ticker, status='incomplete')
        audit['profiles'].append(item)
        if crumb is None:
            get('cookie', ticker)
            crumb = get('crumb', ticker).text.strip()
            if not crumb or len(crumb) > 128 or any(x in crumb for x in ('<', ' ', '\n')):
                raise ValueError('Invalid crumb')
        data = get('quote', ticker, {'symbols': ticker, 'crumb': crumb}).json()['quoteResponse']
        stamp = now()
        if data.get('error') or len(data['result']) != 1:
            raise ValueError('Unexpected quote result')
        source = data['result'][0]
        row = {f: source[f] for f in FIELDS if f in source}
        item.update(fields=row, received=stamp.isoformat())
        payload = validate(row, ticker, stamp)
        upsert(c, cache, [dict(key=key, payload=payload, expires_at=stamp.timestamp()+86400)], ['key'])
        c.commit()
        item.update(status='stored', snapshot_id=digest(payload))


def run_snapshots(engine, output):
    audit = dict(stage='snapshots', status='incomplete', attempts=[], profiles=[])
    with output.open('x') as stream, exclusive(engine, 'fundamentals-yahoo') as c:
        os.fchmod(stream.fileno(), 0o600)
        if c is None:
            raise RuntimeError('Yahoo lock unavailable')
        verify_target(c)
        try:
            with Session(impersonate='chrome', retry=0, curl_options={
                    CurlOpt.FRESH_CONNECT: 1, CurlOpt.FORBID_REUSE: 1}) as session:
                collect(c, session, audit)
            audit['status'] = 'complete'
        except Exception as exc:
            audit['failure'] = type(exc).__name__
            raise RuntimeError('Snapshot pilot stopped. Inspect private audit and ledger.') from None
        finally:
            json.dump(audit, stream, indent=2)
