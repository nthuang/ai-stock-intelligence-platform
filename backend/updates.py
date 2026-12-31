"""Authenticated refresh jobs. The serving engine remains read-only."""
from datetime import timedelta
from functools import lru_cache
import os
from typing import Literal

from fastapi import APIRouter, HTTPException
import httpx
from sqlalchemy import create_engine, select, func

from backend.db import engine
from backend.financial_ingestion import SecFetch, refresh_company, refresh_market_snapshot
from backend.market_calendar import MARKET_TIMEZONE
from backend.models import NewsObservation, StockPrice, FinancialObservation, FinancialFiling
from backend.news import safe_url, is_article, story_key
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
            if not url or not is_article(url, row['title']) or story_key(row["title"]) in seen or url in seen or row['event_group'] in seen:
                continue
            seen.update([url, story_key(row['title']), row['event_group']])
            articles.append(dict(title=row['title'], excerpt=row['excerpt'], publisher=row['publisher'],
                published_at=row['published_at'], url=url,
                provider=row['provenance'].get('retrieval_provider', 'stored')))
            if len(articles) == 15:
                break
    return {'articles': articles}


@lru_cache(maxsize=1)
def writer():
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


def next_run(now):
    at = now.replace(hour=22, minute=15, second=0, microsecond=0)
    if at <= now:
        at += timedelta(days=1)
    while at.weekday() >= 5:
        at += timedelta(days=1)
    return at.isoformat()


def selected(action):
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
                    running=running, last_success=state.get('last_success'),
                    freshness=freshness, progress=state.get('progress') if running else None,
                    error=error, errors=state.get('errors', {}))


def require_ok(result):
    if result['status'] not in ('ok','cached','no_results') or any(
            f['status'] not in ('indexed','unchanged') for f in result.get('filings', [])):
        raise Stopped('Source unavailable. Check configuration, limits and saved data.')


def refresh_source(meter, source, progress):
    db = meter.engine
    if source == 'prices':
        return prices(meter, progress)
    if source == 'sentiment':
        from backend.sentiment.inference import LocalSentiment
        from backend.sentiment.service import classify
        return require_ok(classify(db, LocalSentiment(os.environ['SENTIMENT_MODEL_DIRECTORY']), tickers=equities()))
    if source == 'filings':
        from backend.filings.ingestion import refresh_filings
        from backend.filings.parsing import PinnedTokenizer
        from backend.filings.embeddings import LocalEmbedder
        from backend.filings.indexing import index_corpus
        folder = os.environ['FILING_MODEL_DIRECTORY']
        tokenizer = PinnedTokenizer(folder)
    cookies = httpx.Cookies()
    for ticker in equities():
        progress(source, ticker)
        now = meter.clock()
        if source == 'news':
            if not os.getenv('TAVILY_API_KEY'):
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
            if (result.get('observation_storage', {}).get('status') != 'ok'
                    or result.get('diagnostics', {}).get('rss_fallback') == 'error'):
                raise Stopped('News refresh incomplete')
        elif source == 'statements':
            result = refresh_company(db, ticker, now=now, fetch=SecFetch(meter, source))
        elif source == 'filings':
            result = refresh_filings(db, ticker, tokenizer, approved=True, limit=2, now=now,
                                     fetch=SecFetch(meter, source))
        elif source == 'snapshots':
            result = refresh_market_snapshot(db, ticker, now=now, meter=meter, cookies=cookies)
        else:
            raise Stopped('Unknown source')
        require_ok(result)
    if source == 'filings':
        progress(source, 'index')
        require_ok(index_corpus(db, LocalEmbedder(folder), max_chunks=10000))


def run(meter, action, batch):
    """Session lock spans commits. A crashed one-time approval cannot be reused."""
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
                    save(c, 'control', dict(control, next=next_run(now)))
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
        try:
            errors = state.setdefault('errors', {})
            failed = set()
            completed = 0
            partial = False
            for source in batch:
                family = {'news':'tavily','statements':'sec','filings':'sec','sentiment':'local'}.get(source,'yahoo')
                if family in failed:
                    continue
                progress(source)
                try:
                    result = refresh_source(meter, source, progress)
                except Exception as exc:
                    failed.add(family)
                    errors[source] = state['progress']+' · '+(str(exc) if isinstance(exc, Stopped) else 'Refresh failed')
                    continue
                completed += 1
                errors.pop(source, None)
                if (result or {}).get('issues'):
                    partial = True
                    errors[source] = ' / '.join(result['issues'])
                if source == 'prices':
                    state['prices_added'] = result['added']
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
            state.update(running=False, progress=None)
            with db.begin() as c:
                save(c, 'job', state)
        return state


@router.post('/updates/{action}')
def update(action: Literal['data','news','enable','disable','stop','reset']):
    db = writer()
    if db is None:
        raise HTTPException(409, 'Updates disabled')
    try:
        if action in ('data','news'):
            state = run(Meter(db, approved=True), action, selected(action))
            return {'ok': state['batch_ok']}
        else:
            with ledger(db) as c:
                control = read(c, 'control')
                if action == 'enable':
                    if not schedule_allowed() or control.get('killed') or any(Meter.pending(c,p) for p in ('yahoo','sec','tavily')):
                        raise Stopped('Automatic updates disabled')
                    control.update(auto=True, next=next_run(utcnow()))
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
        run(Meter(writer(), approved=True), 'scheduled', selected('scheduled'))
