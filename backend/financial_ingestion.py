"""Bounded, cached SEC ingestion, separate from minute-by-minute price refresh."""
from datetime import datetime, timedelta, timezone
import os
import re
import time
import httpx
from sqlalchemy import select
from backend.models import (FinancialCompany, FinancialObservation, FinancialFiling, FinancialCache,
                            FinancialRefresh, FinancialBudget)
from backend.financial_data import digest, normalize, cik_for, utc
from backend.news_cache import exclusive


def sec_contact():
    if os.getenv('SEC_CONTACT_FILE') == '/srv/keys/sec-contact':
        from pathlib import Path
        return Path('/srv/keys/sec-contact').read_text().strip()
    return os.getenv('SEC_USER_AGENT','')


def setting(name, default, minimum, maximum):
    try:
        return max(minimum, min(maximum, int(os.getenv(name, str(default)))))
    except ValueError:
        return default


def upsert(connection, table, rows, keys, update=True):
    if not rows:
        return
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    from sqlalchemy.dialects.sqlite import insert as sqlite_insert
    insert = pg_insert if connection.dialect.name == 'postgresql' else sqlite_insert
    for offset in range(0, len(rows), 200):
        statement = insert(table).values(rows[offset:offset+200])
        statement = (statement.on_conflict_do_update(index_elements=keys,
            set_={c.name: getattr(statement.excluded, c.name) for c in table.c if c.name not in keys})
            if update else statement.on_conflict_do_nothing(index_elements=keys))
        connection.execute(statement)


class SecFetch:
    def __init__(self, meter, source):
        self.meter, self.source = meter, source

    def __call__(self, url, headers):
        from backend.refresh_accounting import decode
        from hashlib import sha256
        import base64
        html = '/Archives/' in url
        if html:
            headers = {**headers, 'Accept': 'text/html'}
        raw = self.meter.get(self.source, url, headers=headers)
        if html:
            return {'raw_base64': base64.b64encode(raw).decode('ascii'), 'sha256': sha256(raw).hexdigest()}
        return decode(raw)


def transport(url, headers):
    raise RuntimeError('Use the metered SEC refresh')


def cached_sec(connection, url, user_agent, now, fetch=transport, sleep=time.sleep, *, daily=False):
    key = digest(url)
    cache = FinancialCache.__table__
    row = connection.execute(select(cache).where(cache.c.key == key)).mappings().first()
    if fetch is transport:
        from backend.refresh_accounting import Meter
        fetch = SecFetch(Meter(connection.engine), 'statements')
    # The ordinary SEC cache lasts 24 hours. A prior day's run can have
    # finished a little later than today's scheduled start, including DST.
    ttl = setting('FUNDAMENTALS_TTL_HOURS', 24, 1, 168) * 3600
    hit = bool(row and row['expires_at'] > now.timestamp() + (max(0,ttl-12*3600) if daily else 0))
    if isinstance(fetch, SecFetch):
        fetch.meter.logical(fetch.source, hit)
    if hit:
        return row['payload']
    budget = FinancialBudget.__table__
    daily_key = now.strftime('sec:%Y-%m-%d')
    for attempt in range(1 if isinstance(fetch, SecFetch) else 3):
        used = connection.execute(select(budget).where(budget.c.key == daily_key)).mappings().first()
        pace = connection.execute(select(budget).where(budget.c.key == 'sec:pace')).mappings().first()
        if used and used['requests'] >= setting('SEC_DAILY_REQUEST_LIMIT', 60, 1, 500):
            raise RuntimeError('SEC daily request budget exhausted')
        delay = max(0, (pace['last_request'] if pace else 0) + .55 - time.time())
        sleep(delay)
        stamp = time.time()
        upsert(connection, budget, [dict(key=daily_key, requests=(used['requests'] if used else 0)+1, last_request=stamp),
                                   dict(key='sec:pace', requests=0, last_request=stamp)], ['key'])
        connection.commit()  # failed attempts also consume the persistent budget
        try:
            payload = fetch(url, {'User-Agent': user_agent, 'Accept-Encoding': 'gzip, deflate', 'Accept': 'application/json'})
            if not isinstance(payload, dict):
                raise ValueError('Invalid SEC payload')
            upsert(connection, cache, [dict(key=key, payload=payload, expires_at=now.timestamp()+ttl)], ['key'])
            connection.commit()
            return payload
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code in (403, 429):
                # Stop all symbols for at least ten minutes, rather than retrying a ban.
                upsert(connection, budget, [dict(key='sec:blocked', requests=0, last_request=time.time()+600)], ['key'])
                connection.commit()
                raise RuntimeError('SEC access limited; retry after cooldown') from None
            if isinstance(fetch, SecFetch) or exc.response.status_code < 500 or attempt == 2:
                raise RuntimeError('SEC request failed') from None
        except (httpx.TimeoutException, httpx.NetworkError):
            if isinstance(fetch, SecFetch) or attempt == 2:
                raise RuntimeError('SEC provider unavailable') from None
        sleep(2**attempt)
    raise RuntimeError('SEC provider unavailable')


def persist(connection, company, filings, observations, *, existing_company=False):
    """One caller-owned transaction, append-only source versions."""
    if not observations:
        raise ValueError('No supported financial observations; previous data preserved')
    if len(observations) > 100_000:
        raise ValueError('Too many financial observations')
    if not existing_company:
        upsert(connection, FinancialCompany.__table__, [company], ['ticker'])
    upsert(connection, FinancialFiling.__table__, filings, ['id'], update=False)
    upsert(connection, FinancialObservation.__table__, observations, ['id'], update=False)


def refresh_company(engine, ticker, *, now=None, fetch=transport, sleep=time.sleep, daily=False):
    """Agent-ready explicit refresh service. Read APIs never spend provider credits."""
    now = now or datetime.now(timezone.utc)
    if (os.getenv('DATA_MODE', 'live') != 'live' and not isinstance(fetch, SecFetch)) or os.getenv('DEPLOYMENT_MODE') == 'public_demo':
        return {'status': 'disabled_offline'}
    if ticker in ('SPY', 'QQQ'):
        return {'status': 'not_applicable'}
    if not re.fullmatch(r'[A-Z]{1,5}(?:-[A-Z])?', ticker):
        return {'status': 'unsupported'}
    user_agent = sec_contact()
    if not re.search(r'\S+@\S+\.\S+', user_agent) or len(user_agent) < 12:
        return {'status': 'configuration_required', 'message': 'Set SEC_USER_AGENT to your application name and real contact email'}
    with exclusive(engine, 'fundamentals-provider') as connection:
        if connection is None:
            return {'status': 'busy'}
        state = FinancialRefresh.__table__
        previous = connection.execute(select(state).where(state.c.ticker == ticker)).mappings().first()
        if not daily and previous and utc(previous['next_attempt']) > now:
            if isinstance(fetch, SecFetch):
                fetch.meter.logical(fetch.source, True)
            return {'status': previous['status'], 'cache_hit': True}
        block = connection.scalar(select(FinancialBudget.last_request).where(FinancialBudget.key == 'sec:blocked'))
        if block and block > time.time():
            return {'status': 'rate_limited'}
        try:
            if daily:
                # Use the already verified mapping, never infer a company from a symbol.
                from backend.filings.ingestion import candidates
                from backend.financial_data import FORMS
                from backend.refresh_accounting import read, save
                cik = connection.scalar(select(FinancialCompany.cik).where(
                    FinancialCompany.ticker == ticker, FinancialCompany.synthetic.is_(False)))
                if not cik or not isinstance(fetch, SecFetch):
                    raise ValueError('Missing verified company')
                submissions = cached_sec(connection, f'https://data.sec.gov/submissions/CIK{cik}.json',
                                         user_agent, now, fetch, sleep, daily=True)
                latest = candidates(ticker, cik, submissions, FORMS, 8, now)
                if not latest:
                    raise ValueError('No eligible submissions')
                known = set(connection.scalars(select(FinancialFiling.accession).where(FinancialFiling.ticker==ticker)))
                additions = [(f,url) for f,url in latest if f['accession'] not in known]
                if not additions:
                    upsert(connection, state, [dict(ticker=ticker, last_success=now, last_attempt=now,
                           next_attempt=now+timedelta(hours=22), status='ok',error=None)], ['ticker'])
                    connection.commit()
                    return dict(status='ok', new_filings=0)
            else:
                mapping = cached_sec(connection, 'https://www.sec.gov/files/company_tickers.json', user_agent, now, fetch, sleep)
                cik = cik_for(ticker, mapping)
            if not cik:
                upsert(connection, state, [dict(ticker=ticker, last_success=previous['last_success'] if previous else None,
                    last_attempt=now, next_attempt=now+timedelta(days=1), status='unsupported',
                    error='No SEC ticker-to-CIK mapping found')], ['ticker'])
                connection.commit()
                return {'status': 'unsupported'}
            facts = cached_sec(connection, f'https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json',
                               user_agent, now, fetch, sleep, daily=daily)
            if not daily:
                submissions = cached_sec(connection, f'https://data.sec.gov/submissions/CIK{cik}.json', user_agent, now, fetch, sleep)
            if isinstance(fetch, SecFetch):
                existing = connection.execute(select(FinancialCompany.cik, FinancialCompany.synthetic)
                    .where(FinancialCompany.ticker == ticker)).first()
                if existing and (existing.cik != cik or existing.synthetic):
                    raise ValueError('Unexpected SEC identity')
                now = fetch.meter.clock()
            company, filings, observations = normalize(ticker, cik, facts, submissions, now)
            if daily:
                # A newly filed report can precede its structured facts. Leave
                # its accession uncommitted until the SEC publishes both.
                reported = {o['accession'] for o in observations}
                if any(f['form'] in ('10-K','10-Q') and f['accession'] not in reported for f,_ in additions):
                    raise ValueError('Awaiting corresponding company facts')
                queue = read(connection, ['new-documents',ticker])
                for f,url in additions:
                    if f['accepted_at'] and f['report_date']:
                        queue[f['accession']] = [f['form'],url]
                save(connection, ['new-documents',ticker], queue)
            persist(connection, company, filings, observations, existing_company=daily)
            result = dict(ticker=ticker, last_success=now, last_attempt=now,
                          next_attempt=now+timedelta(hours=setting('FUNDAMENTALS_TTL_HOURS', 24, 1, 168)), status='ok', error=None)
            upsert(connection, state, [result], ['ticker'])
            connection.commit()
            return {'status': 'ok', 'observations': len(observations), 'filings': len(filings), 'cache_hit': False}
        except (ValueError, RuntimeError, httpx.HTTPError) as exc:
            connection.rollback()
            # Never disclose transport URLs or arbitrary provider content in errors.
            result = dict(ticker=ticker, last_success=previous['last_success'] if previous else None,
                          last_attempt=now, next_attempt=now+timedelta(minutes=15),
                          status='provider_error', error='Financial refresh unavailable; stored observations retained')
            upsert(connection, state, [result], ['ticker'])
            connection.commit()
            return {'status': result['status'], 'message': result['error']}


def refresh_market_snapshot(engine, ticker, *, now=None, meter=None, cookies=None, session=None):
    """Optional Yahoo current profile, never used at a historical cutoff."""
    from backend.refresh_accounting import Meter
    from backend.refresh_market import equities, snapshot
    if (meter is None and os.getenv('DATA_MODE', 'live') != 'live') or os.getenv('DEPLOYMENT_MODE') == 'public_demo' or ticker not in equities():
        return {'status': 'disabled'}
    now = now or datetime.now(timezone.utc)
    key = digest(['yahoo-current', ticker])
    with exclusive(engine, 'fundamentals-yahoo') as connection:
        if connection is None:
            return {'status': 'busy'}
        cache = FinancialCache.__table__
        previous = connection.execute(select(cache).where(cache.c.key == key)).mappings().first()
        meter = meter or Meter(engine)
        from backend.market_calendar import quote_status
        hit = bool(previous and previous['expires_at'] > now.timestamp())
        if session:
            hit = hit and quote_status(previous,now)['eligible']
        meter.logical('snapshots', hit)
        if hit:
            return {'status': 'cached'}
        try:
            payload = snapshot(meter, ticker, cookies if cookies is not None else httpx.Cookies())
            if session:
                status = quote_status(dict(payload=payload,expires_at=now.timestamp()+86400),meter.clock())
                if not status['eligible'] or status['observed'] != session:
                    raise ValueError('Quote does not match completed session')
            upsert(connection, cache, [dict(key=key, payload=payload, expires_at=now.timestamp()+86400)], ['key'])
            connection.commit()
            return {'status': 'ok'}
        except Exception:
            connection.rollback()
            return {'status': 'provider_error', 'message': 'Previous current snapshot preserved'}
