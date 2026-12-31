"""Durable ordinary-ingestion reservations. No provider is enabled by default."""
from contextlib import contextmanager
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
import os
import re
import time

import httpx
from sqlalchemy import select

from backend.financial_ingestion import upsert
from backend.models import FinancialBudget, FinancialCache
from backend.news_cache import digest, exclusive

# Provider ceilings in UTC. Yahoo charts, RSS and quote bootstrap share a pool.
LIMITS = {'yahoo': (20, 400), 'sec': (60, 1000), 'tavily': (20, 500)}
SOURCES = ('prices', 'statements', 'filings', 'snapshots', 'news', 'sentiment')
ROUTES = {
    'lookup': ('yahoo', r'https://query1\.finance\.yahoo\.com/v1/finance/search'),
    'prices': ('yahoo', r'https://query1\.finance\.yahoo\.com/v8/finance/chart/([A-Z]{1,5})'),
    'snapshots': ('yahoo', r'https://(fc\.yahoo\.com/|query1\.finance\.yahoo\.com/(v1/test/getcrumb|v7/finance/quote))'),
    'news': ('yahoo', r'https://feeds\.finance\.yahoo\.com/rss/2\.0/headline'),
    'search': ('tavily', r'https://api\.tavily\.com/search'),
    'statements': ('sec', r'https://(www\.sec\.gov/files/company_tickers\.json|data\.sec\.gov/(api/xbrl/companyfacts|submissions)/CIK\d{10}\.json)'),
    'filings': ('sec', r'https://(www\.sec\.gov/files/company_tickers\.json|data\.sec\.gov/submissions/CIK\d{10}\.json|www\.sec\.gov/Archives/edgar/data/\d{1,10}/\d{18}/[A-Za-z0-9_.-]{1,186}\.html?)'),
}
BUDGET = FinancialBudget.__table__
CACHE = FinancialCache.__table__


class Stopped(RuntimeError):
    """Only fixed local messages may be displayed."""


def utcnow():
    return datetime.now(timezone.utc)


def sources():
    return tuple(s for s in SOURCES if s in os.getenv('REFRESH_SOURCES', '').split(','))


def enabled():
    return (os.getenv('DEPLOYMENT_MODE', 'local') == 'local'
            and os.getenv('DATA_MODE') in ('stored', 'live')
            and os.getenv('REFRESH_TRANSPORT') == 'enabled'
            and os.getenv('REFRESH_KILL', '0') == '0')


def read(c, key):
    return c.scalar(select(CACHE.c.payload).where(CACHE.c.key == digest(['refresh-v1', key]))) or {}


def save(c, key, value):
    upsert(c, CACHE, [dict(key=digest(['refresh-v1', key]), payload=value,
                           expires_at=253402300799.)], ['key'])


@contextmanager
def ledger(engine):
    with exclusive(engine, 'ordinary-refresh-ledger') as c:
        if c is None:
            raise Stopped('Accounting busy')
        if c.dialect.name == 'sqlite':
            c.exec_driver_sql('BEGIN IMMEDIATE')
        yield c
        c.commit()


def usage(c, now):
    result = {}
    for provider, limits in LIMITS.items():
        result[provider] = {}
        for period, stamp, maximum in zip(('daily', 'monthly'), (now.strftime('%Y-%m-%d'), now.strftime('%Y-%m')), limits):
            prefix = f'{provider}:{stamp}:'
            counts = dict(c.execute(select(BUDGET.c.key, BUDGET.c.requests).where(
                BUDGET.c.key.like(prefix+'%'))).all())
            limit = int(os.getenv(f'{provider.upper()}_{period.upper()}_REQUEST_LIMIT', maximum))
            result[provider][period] = {kind: counts.get(prefix+kind, 0)
                                         for kind in ('logical', 'http', 'responses', 'hits')}
            result[provider][period]['limit'] = max(0, min(maximum, limit))
            if provider == 'sec':
                result[provider][period].update(documents=counts.get(prefix+'documents',0),
                                               document_limit=3 if period=='daily' else 12)
            if provider == 'tavily':
                # Before depth accounting every metered search was basic.
                row = result[provider][period]
                advanced = counts.get(prefix+'advanced', 0)
                row.update(basic=row['http']-advanced, advanced=advanced,
                           credits=row['http']+advanced)
                if period == 'monthly':
                    row['credit_limit'] = min(900, max(0, int(os.getenv('TAVILY_MONTHLY_CREDITS',900))))
    return result


def charge(c, provider, now, *kinds):
    periods = usage(c, now)[provider]
    rows = []
    if provider == 'tavily' and 'http' in kinds:
        month = periods['monthly']
        if month['credits'] + (2 if 'advanced' in kinds else 1) > month['credit_limit']:
            raise Stopped('Monthly Tavily credit limit reached')
    for period, stamp in zip(periods.values(), (now.strftime('%Y-%m-%d'), now.strftime('%Y-%m'))):
        if 'documents' in kinds and period['documents'] >= period['document_limit']:
            raise Stopped('SEC document allowance exhausted')
        if 'http' in kinds and period['http'] >= period['limit']:
            raise Stopped(provider + ' request limit reached')
        for kind in kinds:
            rows.append(dict(key=f'{provider}:{stamp}:{kind}', requests=period[kind]+1,
                             last_request=now.timestamp()))
    upsert(c, BUDGET, rows, ['key'])


def retry_time(response, now):
    raw = response.headers.get('retry-after', '')
    try:
        until = now + int(raw) if raw.isdigit() else parsedate_to_datetime(raw).timestamp()
    except (ValueError, TypeError, OverflowError):
        until = now
    return max(now + 600, until)


def decode(body):
    obj = json.loads(body)
    if not isinstance(obj, dict):
        raise Stopped('Invalid provider payload')
    if any(obj.get(k) for k in ('next', 'nextPage', 'next_page', 'nextPageToken', 'has_more', 'hasMore', 'next_cursor')):
        raise Stopped('Unexpected pagination')
    return obj


class Meter:
    """One explicit transport call per reservation, including any bootstrap."""
    def __init__(self, engine, *, mock=None, caps=None, clock=utcnow, approved=False):
        if mock is not None and not isinstance(mock, httpx.MockTransport):
            raise TypeError('Only MockTransport can replace the live transport')
        self.approved = approved
        self.engine, self.mock, self.clock = engine, mock, clock
        self.remaining = dict({'yahoo': 17, 'sec': 16, 'tavily': 5} if caps is None else caps)
        self.blocked = set()

    @staticmethod
    def pending(c, provider):
        old = read(c, 'pending')
        return (old if old and old.get('provider') == provider else read(c, ['pending',provider]))

    def check(self, c, provider=None):
        if provider in self.blocked or read(c, 'control').get('killed'):
            raise Stopped('Refresh stopped')
        if provider and self.pending(c, provider):
            raise Stopped('Unresolved dispatch. Review required')

    def logical(self, source, hit=False):
        with ledger(self.engine) as c:
            self.check(c, ROUTES[source][0])
            charge(c, ROUTES[source][0], self.clock(), *(['logical', 'hits'] if hit else ['logical']))

    def get(self, source, url, *, params=None, headers=None, cookies=None, data=None, timeout=10):
        provider, pattern = ROUTES[source]
        if not re.fullmatch(pattern, url) or '..' in url or (data is not None) != (source == 'search'):
            raise Stopped('Unapproved endpoint')
        if source == 'prices':
            from backend.refresh_market import listings
            if url.rsplit('/', 1)[1] not in listings():
                raise Stopped('Unapproved ticker')
        if self.mock is None and (not self.approved or not enabled() or not (
                source in sources() or source == 'search' and 'news' in sources())):
            raise Stopped('Transport disabled')
        timeout = min(10., float(timeout))
        if not 0 < timeout <= 10:
            raise Stopped('Invalid timeout')
        req = httpx.Request('POST' if data else 'GET', url, params=params, json=data,
                            headers={'User-Agent': 'Mozilla/5.0', **(headers or {}), 'Accept-Encoding': 'identity'}, cookies=cookies,
                            extensions={'timeout': httpx.Timeout(timeout).as_dict()})
        # No client redirects, auth negotiation, SDK retries, environment proxies or link walking.
        with ledger(self.engine) as c:
            self.check(c, provider)
            now = self.clock()
            if self.remaining.get(provider, 0) <= 0:
                raise Stopped('Run allowance exhausted')
            if read(c, ['cooldown', provider]).get('until', 0) > now.timestamp():
                raise Stopped(provider + ' cooldown')
            depth = data.get('search_depth','basic') if source == 'search' else None
            if source == 'search' and (depth not in ('basic','advanced') or data.get('auto_parameters')):
                raise Stopped('Unapproved search depth')
            kinds = ['http']
            if depth == 'advanced':
                kinds.append('advanced')
            if source == 'filings' and '/Archives/' in url:
                kinds.append('documents')
            charge(c, provider, now, *kinds)
            pending = dict(provider=provider, source=source, started=now.isoformat(),
                           endpoint=hashlib.sha256(url.encode()).hexdigest())
            save(c, ['pending',provider], pending)
        self.remaining[provider] -= 1
        self.blocked.add(provider)
        deadline = time.monotonic() + timeout
        maximum = 30_000_000 if provider == 'sec' else 512_000 if source == 'news' else 2_000_000
        try:
            with self.mock or httpx.HTTPTransport(retries=0, trust_env=False) as transport:
                response = transport.handle_request(req)
                try:
                    body = bytearray()
                    for part in response.iter_bytes():
                        body.extend(part)
                        if len(body) > maximum or time.monotonic() > deadline:
                            raise Stopped('Response bound exceeded')
                    if time.monotonic() > deadline:
                        raise Stopped('Response deadline exceeded')
                finally:
                    response.close()
        except Exception:
            # Leave the durable reservation open even on a process crash.
            raise Stopped('Dispatch incomplete. Review required') from None
        code = response.status_code
        with ledger(self.engine) as c:
            if self.pending(c, provider) != pending:
                raise Stopped('Request receipt mismatch')
            charge(c, provider, now, 'responses')
            save(c, ['pending',provider], {})
            save(c, ['receipt', provider], dict(pending, status=code, received=self.clock().isoformat()))
            if code in (401, 403, 429) or code >= 500:
                save(c, ['cooldown', provider], {'until': retry_time(response, self.clock().timestamp())})
        if code != 200 and not (url == 'https://fc.yahoo.com/' and code == 404):
            raise Stopped(f'{provider} HTTP {code}')
        if 'link' in response.headers or 'x-next-page' in response.headers:
            raise Stopped('Unexpected pagination')
        if cookies is not None:
            response.request = req
            cookies.extract_cookies(response)
        self.blocked.discard(provider)
        return bytes(body)
