"""Authenticated refresh jobs. The serving engine remains read-only."""
from datetime import timedelta, timezone
from zoneinfo import ZoneInfo
from math import ceil
from functools import lru_cache
import os
from typing import Literal

from fastapi import APIRouter, HTTPException
import httpx
from sqlalchemy import create_engine, select, func

from backend.db import engine
from backend.financial_ingestion import SecFetch, refresh_company, refresh_market_snapshot
from backend.market_calendar import MARKET_TIMEZONE, session_bounds
from backend.models import NewsObservation, StockPrice, FinancialObservation, FinancialFiling
from backend.news import safe_url, is_article, story_key, publisher_priority, refresh_key
from backend.news_cache import exclusive, get_news
from backend.refresh_accounting import Meter, Stopped, enabled, ledger, read, save, sources, usage, utcnow
from backend.refresh_market import equities, prices

router = APIRouter()


@router.get('/news/recent/{ticker}')
def recent_news(ticker: str):
    from backend.public_demo import active
    from backend.universe import names
    if ticker not in names(engine):
        return {'articles': []}
    now = utcnow()
    table = NewsObservation.__table__
    with engine.connect() as c:
        rows = c.execute(select(table).where(table.c.ticker == ticker,
            table.c.synthetic == active(), table.c.first_observed_at <= now,
            table.c.published_at <= now).order_by(table.c.published_at.desc(),
            table.c.first_observed_at.desc(), table.c.id).limit(100)).mappings()
        seen, articles = set(), []
        for row in rows:
            url = safe_url(row['canonical_url'])
            if not url or not is_article(url, row['title'], row['excerpt'] or '') or story_key(row["title"]) in seen or url in seen or row['event_group'] in seen:
                continue
            seen.update([url, story_key(row['title']), row['event_group']])
            articles.append(dict(title=row['title'], excerpt=row['excerpt'], publisher=row['publisher'],
                published_at=row['published_at'], url=url,
                provider=row['provenance'].get('retrieval_provider', 'stored')))
            if len(articles) == 15:
                break
    # Prefer established reporting within the same two-day publication window.
    articles.sort(key=lambda a: (a['published_at'].date().toordinal()//2,
                                 publisher_priority(a), a['published_at']), reverse=True)
    return {'articles': articles}


@lru_cache(maxsize=1)
def writer():
    if os.getenv('REFRESH_ROLE') == 'observatory_refresh' and os.getenv('DEPLOYMENT_MODE') == 'local':
        return create_engine(engine.url, pool_pre_ping=True, hide_parameters=True,
                             connect_args={'options': '-c role=observatory_refresh -c default_transaction_read_only=off'})
    url = os.getenv('REFRESH_DATABASE_URL')
    if not url or os.getenv('DEPLOYMENT_MODE', 'local') != 'local':
        return None
    from sqlalchemy.engine import make_url
    target = make_url(url)
    if any(getattr(target, k) != getattr(engine.url, k) for k in ('drivername','database','host','port','query')):
        raise Stopped('Writer target mismatch')
    if target.username == engine.url.username:
        raise Stopped('Dedicated writer required')
    return create_engine(url, pool_pre_ping=True, hide_parameters=True)


def schedule_allowed():
    return enabled() and os.getenv('REFRESH_SCHEDULE') == 'enabled'


PACIFIC = ZoneInfo('America/Los_Angeles')


def next_run(now, group='market'):
    hour, minute = {'market':(15,15),'valuation':(17,0),'sec':(18,0)}[group]
    at = now.astimezone(PACIFIC).replace(hour=hour, minute=minute, second=0, microsecond=0)
    if at <= now:
        at += timedelta(days=1)
    while group != 'sec' and not session_bounds(at.date().isoformat()):
        at += timedelta(days=1)
    return at.astimezone(timezone.utc).isoformat()


def news_symbols(c):
    from backend.models import WatchlistEntry
    from backend.universe import limit
    if os.getenv('NEWS_FOLLOW_WATCHLIST') != 'enabled':
        return equities()
    rows = c.execute(select(WatchlistEntry.ticker, WatchlistEntry.active).order_by(WatchlistEntry.ticker)).all()
    # An empty, unseeded table has five legacy UI defaults, only three approved.
    if not rows:
        return equities()
    active = tuple(t for t, enabled in rows if enabled and t not in ('SPY','QQQ'))
    if not active or len(active) > limit():
        raise Stopped('Check active news watchlist')
    return active


def next_news(now, count, monthly, *, reserving=False):
    from backend.news import search_depth
    cost = count * (2 if search_depth() == 'advanced' else 1)
    capacity = monthly['credit_limit']
    left = capacity - monthly['credits'] - (cost if reserving else 0)
    month_end = (now.replace(day=28) + timedelta(days=4)).replace(day=1,hour=0,minute=0,second=0,microsecond=0)
    # Space whole batches across even the longest month. Manual use also
    # reduces the number of remaining slots. Never compress below six hours.
    slots = max(1, capacity // cost)
    seconds = max(21600, ceil(31 * 86400 / slots))
    if left < cost:
        return max(now + timedelta(seconds=seconds), month_end).isoformat()
    seconds = max(seconds, ceil((month_end-now).total_seconds() / (left//cost + 1)))
    return (now + timedelta(seconds=seconds)).isoformat()


def plan(c, now, previous=None):
    due = {}
    ready = []
    available_sources = selected('scheduled')
    groups = {'market':('prices',), 'valuation':('snapshots',),
              'sec':('statements','filings'), 'news':('news','sentiment')}
    for group, allowed in groups.items():
        jobs = [s for s in available_sources if s in allowed]
        if not jobs:
            continue
        old = (previous or {}).get('due', {}).get(group)
        if old and old > now.isoformat():
            due[group] = old
            continue
        if group != 'news':
            due[group] = next_run(now,group)
            day = now.astimezone(PACIFIC)
            eligible = group == 'sec' or (session_bounds(day.date().isoformat()) and
                                          (day.hour,day.minute) >= ((17,0) if group=='valuation' else (15,15)))
            if previous and eligible and (old or not previous.get('due')):
                ready.extend(jobs)
        else:
            symbols = news_symbols(c)
            month = usage(c,now)['tavily']['monthly']
            due[group] = next_news(now,len(symbols),month,reserving=bool(previous))
            if previous:
                ready.extend(jobs)
    if not due:
        raise Stopped('No scheduled sources')
    return dict(due=due, next=min(due.values())), tuple(ready)


def refresh_meter(db):
    return Meter(db, approved=True, clock=utcnow, caps={'yahoo':8, 'tavily':20, 'sec':9})


def selected(action):
    if action == 'data' and os.getenv('REFRESH_ROLE') == 'observatory_refresh':
        return tuple(s for s in sources() if s == 'prices')
    return tuple(s for s in sources() if action == 'scheduled' or
                 (s in ('news', 'sentiment')) == (action == 'news'))


def ticket(action):
    return ['approval', os.getenv('REFRESH_APPROVAL', ''), action]


def available(c, action):
    return bool(enabled() and selected(action) and writer() is not None and
                (schedule_allowed() or os.getenv('REFRESH_APPROVAL') and not read(c, ticket(action))))


@router.get('/updates')
def status():
    if os.getenv('DEPLOYMENT_MODE', 'local') != 'local':
        raise HTTPException(404)
    with engine.connect() as c:
        state, control = read(c, 'job'), read(c, 'control')
        killed = bool(control.get('killed'))
        holds = [p for p in ('yahoo','sec','tavily') if Meter.pending(c,p)]
        auto = bool(control.get('auto') and schedule_allowed() and not killed)
        ready = not killed
        running = bool(state.get('running'))
        error = state.get('error')
        if holds and not running:
            error = 'Dispatch needs review for ' + ', '.join(holds)
        if running:
            with exclusive(engine, 'ordinary-refresh-job') as probe:
                if probe is not None:
                    running = False
                    error = 'Refresh interrupted. Check the last saved update.'
        freshness = dict(state.get('freshness', {}))
        for name, column in [('Latest price session', StockPrice.date),
                             ('Statements retrieved', FinancialObservation.retrieved_at),
                             ('Filing metadata retrieved', FinancialFiling.retrieved_at),
                             ('News first observed', NewsObservation.first_observed_at)]:
            stamp = c.scalar(select(func.max(column)))
            if stamp:
                freshness[name] = stamp.isoformat()
        data, news = (ready and available(c, a) for a in ('data','news'))
        return dict(enabled=data or news, data=data, news=news, killed=killed, writer=writer() is not None,
                    auto=auto, scheduling=ready and schedule_allowed() and writer() is not None,
                    next=control.get('next') if auto else None, usage=usage(c, utcnow()),
                    running=running, status=state.get('status'),
                    last_completed=state.get('completed'), last_success=state.get('last_success'),
                    freshness=freshness, progress=state.get('progress') if running else None,
                    error=error, errors=state.get('errors', {}))


def require_ok(result):
    # Statements return a count. Document ingestion returns individual statuses.
    filings = result.get('filings', [])
    if type(filings) is int and filings >= 0:
        filings = []
    if result['status'] not in ('ok','cached','no_results') or not isinstance(filings,list) or any(
            f['status'] not in ('indexed','unchanged') for f in filings):
        raise Stopped('Source unavailable. Check configuration, limits and saved data.')


def queued_filings(meter, progress):
    from backend.filings.ingestion import refresh_filings
    from backend.filings.parsing import PinnedTokenizer
    from backend.filings.embeddings import LocalEmbedder
    from backend.filings.indexing import index_corpus
    db = meter.engine
    folder = os.environ['FILING_MODEL_DIRECTORY']
    processed = {}
    tokenizer = None
    for ticker in equities():
        with db.connect() as c:
            queue = read(c, ['new-documents',ticker])
            if not queue:
                continue
            if any(p['documents'] >= p['document_limit'] for p in usage(c,meter.clock())['sec'].values()):
                raise Stopped('SEC document allowance exhausted')
        # One previously unseen report per company per daily check.
        accession = next(iter(queue))
        progress('filings',ticker)
        tokenizer = tokenizer or PinnedTokenizer(folder)
        result = refresh_filings(db,ticker,tokenizer,approved=True,limit=8,now=meter.clock(),
                                 fetch=SecFetch(meter,'filings'),queued=True,
                                 approved_documents={accession:tuple(queue[accession])})
        require_ok(result)
        if len(result.get('filings',[])) != 1:
            raise Stopped('Unexpected filing selection')
        processed[ticker] = accession
    if processed:
        progress('filings','index')
        require_ok(index_corpus(db,LocalEmbedder(folder),max_chunks=10000))
        with db.begin() as c:
            for ticker, accession in processed.items():
                queue = read(c,['new-documents',ticker])
                queue.pop(accession)
                save(c,['new-documents',ticker],queue)
    return {'status':'ok'} if processed else {'status':'unchanged'}


def refresh_source(meter, source, progress):
    db = meter.engine
    if source == 'prices':
        return prices(meter, progress)
    if source == 'sentiment':
        from backend.sentiment.inference import LocalSentiment
        from backend.sentiment.service import classify
        with db.connect() as c:
            symbols = news_symbols(c)
        return require_ok(classify(db, LocalSentiment(os.environ['SENTIMENT_MODEL_DIRECTORY']), tickers=symbols, limit=200))
    if source == 'filings' and getattr(meter,'scheduled',False):
        return queued_filings(meter,progress)
    if source == 'filings':
        from backend.filings.ingestion import refresh_filings
        from backend.filings.parsing import PinnedTokenizer
        from backend.filings.embeddings import LocalEmbedder
        from backend.filings.indexing import index_corpus
        folder = os.environ['FILING_MODEL_DIRECTORY']
        tokenizer = PinnedTokenizer(folder)
    skipped = []
    cookies = httpx.Cookies()
    with db.connect() as c:
        symbols = news_symbols(c) if source == 'news' else equities()
    for ticker in symbols:
        progress(source, ticker)
        now = meter.clock()
        if source == 'news':
            if not refresh_key():
                raise Stopped('News key unavailable')
            from backend import news, universe
            companies = universe.names(db)
            if ticker not in companies:
                raise Stopped('Add the verified listing before refreshing its news')
            token = news.company_context.set(companies)
            try:
                result = get_news(db, ticker, now.astimezone(MARKET_TIMEZONE).date().isoformat(), recent=meter)
            finally:
                news.company_context.reset(token)
            if result['status'] in ('daily_limit','monthly_limit'):
                raise Stopped('News search limit reached')
            if (result.get('observation_storage', {}).get('status') != 'ok'
                    or result.get('diagnostics', {}).get('rss_fallback') == 'error'):
                raise Stopped('News refresh incomplete')
        elif source == 'statements':
            result = refresh_company(db, ticker, now=now, fetch=SecFetch(meter, source),
                                     daily=getattr(meter,'scheduled',False))
        elif source == 'filings':
            result = refresh_filings(db, ticker, tokenizer, approved=True, limit=2, now=now,
                                     fetch=SecFetch(meter, source))
        elif source == 'snapshots':
            session = None
            if getattr(meter,'scheduled',False):
                session = now.astimezone(PACIFIC).date().isoformat()
                with db.connect() as c:
                    latest = c.scalar(select(func.max(StockPrice.date)).where(StockPrice.ticker==ticker))
                if not latest or latest.date().isoformat() != session:
                    skipped.append(ticker+' has no validated close')
                    continue
            result = refresh_market_snapshot(db, ticker, now=now, meter=meter, cookies=cookies,session=session)
        else:
            raise Stopped('Unknown source')
        require_ok(result)
    if skipped:
        return dict(issues=skipped)
    if source == 'filings':
        progress(source, 'index')
        require_ok(index_corpus(db, LocalEmbedder(folder), max_chunks=10000))


def run(meter, action, batch):
    """Session lock spans commits. A crashed one-time approval cannot be reused."""
    meter.scheduled = action == 'scheduled'
    db = meter.engine
    with exclusive(db, 'ordinary-refresh-job') as lease:
        if lease is None:
            raise Stopped('Refresh already running')
        with ledger(db) as c:
            meter.check(c)
            now = meter.clock()
            if meter.mock is None:
                if not batch or batch != selected(action) or db is not writer() or not enabled():
                    raise Stopped('Updates disabled')
                if action == 'scheduled':
                    control = read(c, 'control')
                    if not schedule_allowed() or not control.get('auto') or control['next'] > now.isoformat():
                        return
                    schedule, batch = plan(c, now, control)
                    save(c, 'control', dict(control, **schedule))
                    if not batch:
                        return
                elif not available(c, action):
                    raise Stopped('No approval remaining')
                elif not schedule_allowed():
                    save(c, ticket(action), {'started': now.isoformat()})
            state = read(c, 'job')
            state.update(running=True, progress='Starting', error=None, started=now.isoformat())
            save(c, 'job', state)

        def progress(source, label=''):
            with db.begin() as c:
                meter.check(c)
                state['progress'] = (source+' '+label).strip()
                save(c, 'job', state)
        outcomes = {}
        try:
            errors = state.setdefault('errors', {})
            failed = set()
            completed = 0
            partial = False
            for source in batch:
                if source == 'sentiment' and 'news' in batch:
                    with db.connect() as c:
                        latest = c.scalar(select(func.max(NewsObservation.first_observed_at)))
                    if latest is not None and latest.tzinfo is None:
                        latest = latest.replace(tzinfo=now.tzinfo)
                    if latest is None or latest < now:
                        continue
                family = {'news':'tavily','statements':'sec','filings':'sec','sentiment':'local'}.get(source,'yahoo')
                if family in failed:
                    continue
                progress(source)
                outcomes[source] = 'failed'
                try:
                    if meter.scheduled and source in ('prices','snapshots'):
                        meter.remaining['yahoo'] = 3 if source=='prices' else 5
                    result = refresh_source(meter, source, progress)
                except Exception as exc:
                    failed.add(family)
                    errors[source] = state['progress']+' · '+(str(exc) if isinstance(exc, Stopped) else 'Refresh failed')
                    continue
                outcomes[source] = 'partial' if (result or {}).get('issues') else (result or {}).get('status','ok')
                completed += 1
                errors.pop(source, None)
                if (result or {}).get('issues'):
                    partial = True
                    errors[source] = ' / '.join(result['issues'])
                if source == 'prices':
                    state['prices_added'] = (result or {}).get('added', 0)
                if (result or {}).get('status') != 'unchanged' and not (result or {}).get('issues'):
                    state.setdefault('freshness', {})[source] = (result or {}).get('through', meter.clock().isoformat())
            state['error'] = ' / '.join(errors.values()) or None
            state['batch_ok'] = not failed and not partial
            state['status'] = 'success' if state['batch_ok'] else 'partial' if completed else 'failed'
            if state['batch_ok']:
                state['last_success'] = meter.clock().isoformat()
        except Exception as exc:
            state['status'] = 'failed'
            state['batch_ok'] = False
            state['error'] = state['progress']+' · '+(str(exc) if isinstance(exc, Stopped) else 'Refresh failed')
        finally:
            state.update(running=False, progress=None, completed=meter.clock().isoformat())
            with db.begin() as c:
                save(c, 'job', state)
                if meter.scheduled:
                    for source in outcomes:
                        save(c, ['last-scheduled', source], dict(started=state['started'],
                             completed=state['completed'],status=outcomes[source],error=state.get('errors',{}).get(source)))
        return state


@router.post('/updates/{action}')
def update(action: Literal['data','news','enable','disable','stop','reset']):
    db = writer()
    if db is None:
        raise HTTPException(409, 'Updates disabled')
    try:
        if action in ('data','news'):
            state = run(refresh_meter(db), action, selected(action))
            return {'ok': state['batch_ok']}
        else:
            with ledger(db) as c:
                control = read(c, 'control')
                if action == 'enable':
                    if not schedule_allowed() or control.get('killed'):
                        raise Stopped('Automatic updates disabled')
                    if not control.get('auto'):
                        schedule, _ = plan(c, utcnow())
                        control.update(auto=True, **schedule)
                else:
                    control.update(auto=False, next=None)
                    if action in ('stop','reset'):
                        control['killed'] = action == 'stop'
                save(c, 'control', control)
    except Stopped as exc:
        raise HTTPException(409, str(exc)) from None
    return {'ok': True}


def tick():
    if schedule_allowed() and writer() is not None:
        with engine.connect() as c:
            control = read(c, 'control')
            if not control.get('auto') or control['next'] > utcnow().isoformat():
                return
        run(refresh_meter(writer()), 'scheduled', selected('scheduled'))
