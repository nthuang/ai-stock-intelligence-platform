"""Read-only analytics API with bounded SQL queries and explicit contracts."""
from datetime import date, datetime, timezone
import logging
import os
import re
from pathlib import Path
import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from backend.ai_summary import generate_summary
from backend.db import engine
from backend.models import StockPrice, StockObservation
from backend.refresh import market_refresh
from backend import updates
from backend.schemas import AskRequest, AskResponse, HealthResponse, MoversResponse, StockRecord, SummaryResponse
from backend.research import research
from backend.market_history import MarketMode, eligible, derive
from backend.news import COMPANIES, analysis_cutoff, publication_time
from backend.market_calendar import session_bounds, market_state
from backend.operations import snapshot as operational_snapshot
from backend.access import access_control
from backend.notifications import claim_delivery, complete_delivery, render_report
from backend.schemas import AlertClaimRequest, AlertCompleteRequest, StockNewsRequest, StockNewsResponse
from backend.schemas import WatchlistRequest
from backend import universe
from backend import quantitative
from typing import Literal

logger = logging.getLogger(__name__)


async def refresh_loop():
    while True:
        try:
            await asyncio.to_thread(updates.tick)
        except Exception as exc:
            logger.warning('Scheduled refresh stopped (%s)', type(exc).__name__)
        # Recheck the calendar promptly when a closed market opens.
        await asyncio.sleep(30)


@asynccontextmanager
async def lifespan(app):
    if os.getenv('DEPLOYMENT_MODE', 'local') == 'public_demo' and market_refresh.live:
        raise RuntimeError('Public demo requires DATA_MODE=demo')
    from backend.migrations import require_current
    require_current(engine)
    from backend.public_demo import active,verify
    if active():verify(engine)
    task = asyncio.create_task(refresh_loop()) if updates.schedule_allowed() else None
    try:
        yield
    finally:
        if task:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


app = FastAPI(title="AI Stock Intelligence API", version="0.2.0",
              lifespan=lifespan,
              description="Automatically refreshed stock analytics and rule-based alerts with LLM summaries.")
app.middleware('http')(access_control)
prices = StockPrice.__table__


@app.get("/dashboard", include_in_schema=False)
def dashboard():
    from backend.public_demo import active
    if active():
        from fastapi.responses import HTMLResponse
        html=(Path(__file__).parent/'static'/'dashboard.html').read_text(encoding='utf-8')
        for before,after in [('AAPL','DEMO'),('AMZN','DEMOL'),('MSFT','EDUCO'),('NVDA','DEMOL'),('TSLA','EDUCO'),('Apple','DEMO Learning'),('Amazon','DEMOL Logistics'),('Microsoft','EDUCO Learning'),('Nvidia','DEMOL Logistics'),('Tesla','EDUCO Learning'),('S&amp;P 500 ETF','Fictional broad benchmark'),('Nasdaq-100 ETF','Fictional learning benchmark'),('SPY ·','Fictional broad ·'),('QQQ ·','Fictional learning ·'),('>SPY<','>Fictional broad<'),('>QQQ<','>Fictional learning<'),('Historical demo snapshot','FICTIONAL independently generated demo snapshot')]:html=html.replace(before,after)
        html=html.replace('<option>Fictional broad</option>','<option value="SPY">Fictional broad</option>').replace('<option>Fictional learning</option>','<option value="QQQ">Fictional learning</option>')
        html=html.replace("[...result.tickers,'SPY','QQQ']","[...result.tickers,'DEMO_BENCH','EDU_BENCH']").replace('Benchmarks SPY and QQQ','Fictional benchmarks').replace('relative to SPY','relative to the fictional benchmark')
        html=html.replace('Compare DEMO and DEMO','Compare DEMO and DEMOL').replace("['DEMO','DEMO']","['DEMO','DEMOL']")
        return HTMLResponse(html.replace("<body>", '<body data-public="true">'))
    if os.getenv('DATA_MODE') == 'stored':
        from fastapi.responses import HTMLResponse
        html = (Path(__file__).parent / 'static' / 'dashboard.html').read_text(encoding='utf-8')
        return HTMLResponse(html.replace('<body>', '<body data-stored="true">'))
    return FileResponse(Path(__file__).parent / "static" / "dashboard.html")


@app.get('/assets/dashboard.css', include_in_schema=False)
def dashboard_styles():
    return FileResponse(Path(__file__).parent / 'static' / 'dashboard.css', media_type='text/css')


@app.get('/modules/{module}.js', include_in_schema=False)
def terminal_module(module: Literal['terminal', 'presentation', 'overview', 'research-report', 'everyday']):
    return FileResponse(Path(__file__).parent / 'static' / f'{module}.js', media_type='application/javascript')


@app.get('/assets/filings.js',include_in_schema=False)
def filing_dashboard_script():
    return FileResponse(Path(__file__).parent/'static'/'filings.js',media_type='application/javascript')


@app.get('/assets/screening.js',include_in_schema=False)
def screening_dashboard_script():
    return FileResponse(Path(__file__).parent/'static'/'screening.js',media_type='application/javascript')


@app.get('/assets/sentiment.js',include_in_schema=False)
def sentiment_dashboard_script():
    return FileResponse(Path(__file__).parent/'static'/'sentiment.js',media_type='application/javascript')


@app.get('/assets/portfolio.js',include_in_schema=False)
def portfolio_dashboard_script():
    from backend.public_demo import active
    if active():
        from fastapi.responses import Response
        script=(Path(__file__).parent/'static'/'portfolio.js').read_text(encoding='utf-8').replace('"AAPL":"0.5"','"DEMO":"0.5"')
        return Response(script,media_type='application/javascript')
    return FileResponse(Path(__file__).parent/'static'/'portfolio.js',media_type='application/javascript')


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    # Avoid exposing connection URLs, query parameters, or driver messages.
    logger.error("Database operation failed: %s on %s", type(exc).__name__, request.url.path)
    return JSONResponse(status_code=503, content={"detail": "Database temporarily unavailable"})


def query_records(*, ticker: str | None = None, latest: bool = False,
                  signals: bool = False, limit: int = 50, offset: int = 0,
                  start: date | None = None, end: date | None = None, refresh: bool = True, market_mode: MarketMode = 'retrospective', cutoff=None) -> list[dict]:
    if refresh and cutoff is None and market_mode=='retrospective':
        market_refresh.ensure()
    if cutoff is not None or market_mode=='strict':
        from backend.screening import closed_session
        cutoff = cutoff or datetime.now(timezone.utc)
        if cutoff.tzinfo is None or cutoff > datetime.now(timezone.utc):
            raise HTTPException(422,'Use a timezone-aware past cutoff')
        end = min(end or cutoff.date(),closed_session(cutoff))
    observations = StockObservation.__table__
    statement = select(prices, observations.c.observed_at).outerjoin(
        observations, (prices.c.date == observations.c.date) & (prices.c.ticker == observations.c.ticker))
    monitored = list(universe.names(engine))
    statement = statement.where(prices.c.ticker.in_(monitored))
    if ticker:
        statement = statement.where(prices.c.ticker == ticker.upper())
    if end:
        statement = statement.where(prices.c.date <= datetime.combine(end, datetime.max.time()))
    statement = statement.order_by(prices.c.date.desc(), prices.c.ticker)
    with engine.connect() as connection:
        rows = connection.execute(statement).mappings().all()
    records = [dict(row) for row in eligible(rows,market_mode,cutoff)]
    derive(records, preserve_initial_signal=not (start or end or cutoff))
    if latest and records:
        records = [r for r in records if r['date']==records[0]['date']]
    if signals:
        records = [r for r in records if r['signal'] in ('BIG_GAIN','BIG_DROP')]
    if start:
        records = [r for r in records if r['date'].date() >= start]
    records = records[offset:offset+limit]
    for record in records:
        observed = record.get('observed_at')
        if observed is not None and observed.tzinfo is None:
            # SQLite test storage drops timezone metadata; observations are UTC.
            record['observed_at'] = observed.replace(tzinfo=timezone.utc)
    return records


def latest_records() -> list[dict]:
    rows = query_records(latest=True, limit=1000)
    if not rows:
        raise HTTPException(status_code=404, detail="No stock data found; run ingestion first")
    return rows


def data_age(value: datetime) -> tuple[int, bool]:
    age = (datetime.now(timezone.utc).date() - value.date()).days
    expected = market_state()['latest_completed_session']
    return age, (value.date().isoformat() < expected if expected else True)


@app.get("/")
def root():
    return {"message": "AI Stock Intelligence API is running"}


@app.get("/health", response_model=HealthResponse)
def health():
    monitored = list(universe.names(engine))
    with engine.connect() as connection:
        row_count, latest = connection.execute(select(func.count(), func.max(prices.c.date)).where(prices.c.ticker.in_(monitored))).one()
        observations = StockObservation.__table__
        count, observed_count, observed_at = connection.execute(
            select(func.count(prices.c.id), func.count(observations.c.observed_at), func.min(observations.c.observed_at))
            .select_from(prices.outerjoin(observations, (prices.c.date == observations.c.date) &
                                         (prices.c.ticker == observations.c.ticker)))
            .where(prices.c.date == latest, prices.c.ticker.in_(monitored))).one()
        snapshot_observed_at = observed_at.isoformat() if observed_at and count == observed_count else None
    age, stale = data_age(latest) if latest else (None, True)
    stale = stale or bool(universe.missing_at(engine, latest))
    refresh = market_refresh.status()
    degraded = stale or (market_refresh.live and (refresh["refresh_error"] is not None or refresh["last_successful_fetch"] is None
                                                  or snapshot_observed_at is None))
    from backend.public_demo import active,VERSION
    return {"public_dataset":VERSION if active() else None,"status": "degraded" if degraded else "healthy", "database": "connected",
            "rows": row_count, "latest_date": latest.date().isoformat() if latest else None,
            "age_days": age, "stale": stale, 'latest_snapshot_observed_at': snapshot_observed_at, **refresh}


@app.get('/system/status')
def system_status():
    """Read local state only. Polling this endpoint never refreshes providers."""
    from backend.models import NewsUsage, AlertDelivery
    from backend.news import setting
    now = datetime.now(timezone.utc)
    budgets = {}
    with engine.connect() as connection:
        for name, period, limit in (
            ('daily', now.strftime('day:%Y-%m-%d'), setting('NEWS_DAILY_SEARCH_LIMIT', 20)),
            ('monthly', now.strftime('month:%Y-%m'), setting('NEWS_MONTHLY_SEARCH_LIMIT', 500, 0, 900)),
        ):
            used = connection.scalar(select(NewsUsage.searches).where(NewsUsage.period == period)) or 0
            budgets[name] = {'used': used, 'limit': limit, 'remaining': max(0, limit - used)}
        deliveries = dict(connection.execute(select(AlertDelivery.status, func.count())
                                             .group_by(AlertDelivery.status)).all())
    return {'health': health(), 'market': market_state(), 'ingestion': market_refresh.status(),
            'news_budget_utc': budgets, 'delivery_records': deliveries,
            'delivery_note': 'Database acknowledgments and leases; not inbox delivery confirmation.',
            'process': operational_snapshot()}


@app.get("/stocks", response_model=list[StockRecord])
def get_stocks(ticker: str | None = Query(default=None, min_length=1, max_length=12),
               limit: int = Query(default=50, ge=1, le=1000),
               offset: int = Query(default=0, ge=0), start: date | None = None,
               end: date | None = None, market_mode: MarketMode = 'retrospective', cutoff: datetime | None = None):
    if start and end and start > end:
        raise HTTPException(status_code=422, detail="start must be on or before end")
    return query_records(ticker=ticker, limit=limit, offset=offset, start=start, end=end, market_mode=market_mode, cutoff=cutoff)


@app.get("/tickers", response_model=dict[str, list[str]])
def get_tickers():
    market_refresh.ensure()
    with engine.connect() as connection:
        tickers = connection.execute(select(prices.c.ticker).where(prices.c.ticker.in_(universe.names(engine))).distinct().order_by(prices.c.ticker)).scalars().all()
    return {"tickers": tickers}


@app.get("/latest", response_model=list[StockRecord])
def get_latest():
    return latest_records()


@app.get("/signals", response_model=list[StockRecord])
def get_signals(limit: int = Query(default=50, ge=1, le=1000),
                offset: int = Query(default=0, ge=0)):
    return query_records(signals=True, limit=limit, offset=offset)


@app.get("/signals/latest", response_model=list[StockRecord])
def get_latest_signals():
    return [row for row in latest_records() if row["signal"] in {"BIG_GAIN", "BIG_DROP"}]


@app.get("/top-movers", response_model=MoversResponse)
def get_top_movers():
    rows = latest_records()
    ranked = sorted((row for row in rows if row["daily_return_pct"] is not None),
                    key=lambda row: row["daily_return_pct"], reverse=True)
    return {"date": rows[0]["date"].date().isoformat(),
            "top_gainers": [row for row in ranked if row["daily_return_pct"] > 0][:5],
            "top_losers": [row for row in reversed(ranked) if row["daily_return_pct"] < 0][:5]}


@app.get("/ai-summary/latest", response_model=SummaryResponse)
def ai_summary(eligibility_only: bool = False):
    if eligibility_only:
        rows=query_records(latest=True,limit=1000,refresh=False)
        if not rows:return JSONResponse({'signals':[],'stale':True,'reason':'No stored observations'})
        m=research_metadata(rows)
        return JSONResponse({'signals':[r['ticker'] for r in m['signals']], 'date':m['date'],
            'stale':m['stale'] or m['data_freshness']['session_status']!='closed'
                    or m['date']!=market_state()['market_date'],
            'session':m['data_freshness']['session_status']})
    rows = latest_records()
    result = research(engine, [StockRecord.model_validate(row).model_dump(by_alias=True, mode="json") for row in rows],
                      "Summarize the market and explain significant movements", summary=True, summarize=generate_summary)
    return {**with_quantitative(result, rows), **research_metadata(rows)}


def with_quantitative(result, rows, question=None, benchmark='SPY', sessions=21, window=60):
    if question and re.search(r'nasdaq|\bqqq\b', question, re.I):
        benchmark = 'QQQ'
    elif question and re.search(r'\bspy\b|s&p|broader market', question, re.I):
        benchmark = 'SPY'
    end = rows[0]['date']
    if question and 'this week' in question.lower():
        from backend.market_calendar import year_schedule
        from datetime import timedelta
        monday = end.date() - timedelta(days=end.weekday())
        calendar = year_schedule(end.year)
        sessions = max(1, sum(monday <= day.date() <= end.date() for day in calendar.index))
    data = quantitative.report(engine, benchmark, sessions, window, as_of=end)
    answer = quantitative.question_answer(question or 'Compare the monitored stocks with the broader market today', data, universe.names(engine))
    result['quantitative_context'] = data
    if answer and not result.get('answer', '').startswith('Unsupported ticker(s):'):
        if question and result.get('news_status') == 'not_requested':
            result['answer'] = result['summary'] = answer
        else:
            result['answer'] = result.get('answer', '') + ' ' + answer
            result['summary'] = result.get('summary', '') + ' ' + answer
        result['analysis']['observations'].append({'title': f'Benchmark context ({benchmark})', 'text': answer})
    return result


def research_metadata(rows):
    market_date = rows[0]["date"].date().isoformat()
    age, stale = data_age(rows[0]["date"])
    missing = universe.missing_at(engine, rows[0]['date'])
    stale = stale or bool(missing)
    cutoff = analysis_cutoff(market_date)
    observed = [publication_time(str(row.get('observed_at'))) for row in rows]
    if all(observed):
        cutoff = min(cutoff, *observed)
    bounds = session_bounds(market_date)
    unknown_snapshot = market_refresh.live and not all(observed)
    return {"date": market_date, "stale": stale,
            "signals": [row for row in rows if row["signal"] in {"BIG_GAIN", "BIG_DROP"}],
            "last_successful_fetch": market_refresh.last_success,
            "analysis_cutoff": None if unknown_snapshot else cutoff.isoformat(),
            "data_freshness": {"market_date": market_date, "age_days": age, "stale": stale,
                               "missing_monitored_tickers": missing,
                               "last_successful_fetch": market_refresh.last_success,
                               "mode": "live" if market_refresh.live else "demo",
                               "session_status": 'unknown' if unknown_snapshot else 'no_session' if not bounds else 'provisional' if cutoff < bounds[1] else 'closed',
                               "snapshot_observed_at": min(observed).isoformat() if all(observed) else None,
                               "cutoff_convention": "Same New York session, capped at NASDAQ close and persisted fetch-start time when available. Daily bars may be delayed; fetch time is not an exchange quote timestamp."}}


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest):
    if not request.question.strip():
        raise HTTPException(status_code=422, detail="question must not be blank")
    if not request.sentiment and not request.screening and re.search(r'\bsentiment\b',request.question,re.I):
        from backend.sentiment.api import SentimentQuery
        names=universe.names(engine)
        if os.getenv('DATA_MODE')=='demo':names={**names,'DEMO':'DEMO Learning Company'}
        selected=[ticker for ticker,name in names.items() if re.search(r'\b'+re.escape(ticker)+r'\b|\b'+re.escape(name.split()[0])+r'\b',request.question,re.I)]
        if not 1<=len(selected)<=4 or (not request.cutoff and re.search(r'\b20\d{2}\b|last week|last month|last year|as of',request.question,re.I)):
            answer='Select one to four monitored companies and explicit historical dates in the sentiment workspace or typed sentiment request. No model or provider request was made.'
            return {'date':'','summary':answer,'answer':answer,'llm_source':'rule','model':'stored-sentiment','stale':True,'signals':[],'answer_kind':'clarification'}
        request=request.model_copy(update={'sentiment':SentimentQuery(companies=selected,cutoff=request.cutoff,synthetic=selected==['DEMO'])})
    if request.sentiment:
        from backend.sentiment.api import query
        spec=request.sentiment
        if request.market_mode=='strict':spec=spec.model_copy(update={'market_mode':'strict'})
        if request.cutoff:
            if spec.cutoff and spec.cutoff!=request.cutoff:raise HTTPException(422,'Sentiment and question cutoffs must agree')
            spec=spec.model_copy(update={'cutoff':request.cutoff})
        try:data=query(engine,spec)
        except ValueError as exc:raise HTTPException(422,str(exc)) from None
        answer=' '.join(f"{c['ticker']}: {c['coverage_articles']} stored articles, {c['unique_events']} duplicate-cluster events." for c in data.get('companies',[])) or 'No usable coverage.'
        return {'date':data.get('analysis_cutoff','')[:10],'summary':answer,'answer':answer,
            'llm_source':'rule','model':'stored-sentiment','stale':True,'signals':[],
            'answer_kind':'sentiment','sentiment_context':data,'tools_used':['stored_sentiment']}
    from backend.screening_routing import answer as screen_answer
    screened=screen_answer(engine,request)
    if screened is not None:return screened
    from backend.question_routing import answer
    deterministic = answer(engine, request)
    if deterministic is not None:
        return deterministic
    if request.cutoff or request.market_mode=='strict':
        raise HTTPException(422,'Choose a supported historical price, risk or screening question')
    from backend.research import NEWS_QUESTION
    rows = (latest_records() if NEWS_QUESTION.search(request.question) else
            query_records(latest=True, limit=1000, refresh=False))
    if not rows:
        raise HTTPException(404, 'No stored stock data available')
    result = research(engine, [StockRecord.model_validate(row).model_dump(by_alias=True, mode="json") for row in rows], request.question)
    return {**with_quantitative(result, rows, request.question, request.benchmark, request.sessions, request.window), **research_metadata(rows)}


from backend.agents.state import ResearchRequest, ResearchState


@app.post('/research/analyze', response_model=ResearchState)
def analyze_research(request: ResearchRequest):
    from backend.agents.ondemand import analyze as run
    from backend.agents.checkpointing import CheckpointUnavailable
    try:return run(engine,request)
    except CheckpointUnavailable as exc:raise HTTPException(503,detail=str(exc)) from None


from uuid import UUID


@app.get('/research/{research_id}/checkpoint')
def research_checkpoint_status(research_id: UUID):
    from backend.agents.checkpointing import describe,can_replay,CheckpointUnavailable
    if not can_replay():raise HTTPException(503,detail='Durable research is not enabled')
    try:return describe(engine,str(research_id))
    except CheckpointUnavailable as exc:raise HTTPException(409,detail=str(exc)) from None


@app.post('/research/stream')
def stream_research(request: ResearchRequest):
    from backend.agents.streaming import response
    return response(engine,request)


@app.post('/research/{research_id}/resume/stream')
def stream_resume_research(research_id: UUID):
    from backend.agents.streaming import response
    return response(engine,research_id=str(research_id),resume=True)


@app.post('/research/{research_id}/resume', response_model=ResearchState)
def resume_research(research_id: UUID):
    from backend.agents.checkpointing import execute,can_replay,CheckpointUnavailable
    if not can_replay():raise HTTPException(503,detail='Durable research is not enabled')
    try:return execute(engine,thread_id=str(research_id),resume=True)
    except CheckpointUnavailable as exc:raise HTTPException(409,detail=str(exc)) from None


@app.post("/stock-news", response_model=StockNewsResponse)
def stock_news(request: StockNewsRequest):
    """Always research news for exactly the company and session displayed."""
    ticker = request.ticker.strip().upper()
    if ticker not in universe.names(engine):
        raise HTTPException(status_code=422, detail="Select a monitored company")
    rows = query_records(ticker=ticker, start=request.date, end=request.date, limit=1)
    if not rows:
        raise HTTPException(status_code=404, detail="No stored price for this company and session")
    result = research(engine, [StockRecord.model_validate(row).model_dump(by_alias=True, mode="json") for row in rows],
                      f"What news could help explain {ticker}'s stock move?")
    return {**with_quantitative(result, rows, f'Compare {ticker} with the broader market today'), **research_metadata(rows), "ticker": ticker}


@app.post("/notifications/claim")
def claim_alert(request: AlertClaimRequest):
    allowed=os.getenv('ALERT_EMAIL','').strip()
    if (allowed or os.getenv('DATA_MODE')!='demo') and (
            not re.fullmatch(r'[^@,;\s<>]+@[^@,;\s<>]+',allowed)
            or request.recipient.casefold()!=allowed.casefold()):
        raise HTTPException(status_code=403,detail='Recipient is not configured for delivery')
    rows = query_records(latest=True,limit=1000,refresh=False)
    if not rows:return {'allowed':False,'reason':'ineligible_snapshot'}
    metadata = research_metadata(rows)
    if (request.date != market_state()['market_date']
            or request.date != metadata["date"] or metadata["stale"] or not metadata["signals"]
            or metadata['data_freshness']['session_status'] != 'closed'):
        return {"allowed": False, "reason": "ineligible_snapshot"}
    if "@" not in request.recipient or any(c.isspace() for c in request.recipient):
        raise HTTPException(status_code=422, detail="A recipient address is required")
    claim = claim_delivery(engine, request.date, request.recipient)
    if claim["allowed"]:
        # Delivery is independent of model and news budgets. No implicit live work.
        from backend.analysis import analyze_snapshot
        performance=[StockRecord.model_validate(row).model_dump(by_alias=True,mode='json') for row in rows]
        analysis=analyze_snapshot(performance)
        result=dict(performance=performance,analysis=analysis,market_overview=analysis['overview'],
                    news_status='Not requested for scheduled mail',llm_source='Stored calculations',
                    model='none',generated_at=datetime.now(timezone.utc).isoformat())
        claim["html"] = render_report({**with_quantitative(result, rows), **metadata})
    return claim


@app.post("/notifications/complete")
def complete_alert(request: AlertCompleteRequest):
    if not complete_delivery(engine, request.key, request.token):
        raise HTTPException(status_code=409, detail="Delivery lease changed or is unavailable")
    return {"recorded": True}


@app.get('/watchlist')
def watchlist():
    return {'stocks': universe.entries(engine), 'benchmarks': universe.BENCHMARKS,
            'max_size': universe.limit(), 'editable': market_refresh.live and os.getenv('DEPLOYMENT_MODE', 'local') == 'local'}


@app.post('/watchlist', status_code=201)
def add_watchlist(request: WatchlistRequest):
    result = universe.change(engine, request.ticker)
    market_refresh.success_clock = None
    return result


@app.delete('/watchlist/{ticker}')
def remove_watchlist(ticker: str):
    return universe.change(engine, ticker, remove=True)


@app.get('/analytics')
def analytics(market_mode: MarketMode = 'retrospective', cutoff: datetime | None = None, benchmark: Literal['SPY', 'QQQ'] = 'SPY',
              sessions: int = Query(21, ge=1, le=126, description='Cumulative return/drawdown period in exchange sessions; requires sessions + 1 prices'),
              window: int = Query(60, ge=20, le=126, description='Full rolling return window for volatility, beta, correlation and Sharpe')):
    """Computed price returns, relative percentage points, risk and anomalies.

    No dividends/reinvestment or risk-free yield; annualization uses 252 sessions.
    Null means insufficient aligned history or undefined variance. Volume and
    Z-score baselines use the preceding 20 sessions, excluding the current bar.
    Latest bars may be provisional; ETF returns are proxies, not index returns.
    """
    if cutoff is None and market_mode=='retrospective':
        market_refresh.ensure()
    else:
        cutoff = cutoff or datetime.now(timezone.utc)
        if cutoff.tzinfo is None or cutoff > datetime.now(timezone.utc):
            raise HTTPException(422,'Use a timezone-aware past cutoff')
    from backend.screening import closed_session
    return quantitative.report(engine, benchmark, sessions, window, market_mode=market_mode,
                               cutoff=cutoff, as_of=closed_session(cutoff) if cutoff else None)


@app.get('/benchmarks')
def benchmarks(market_mode: MarketMode = 'retrospective', cutoff: datetime | None = None):
    """Benchmark snapshots are separate from monitored equity/alert responses."""
    from backend.market_history import policy
    from backend.screening import closed_session
    if cutoff is None and market_mode == 'retrospective':
        market_refresh.ensure()
    else:
        cutoff = cutoff or datetime.now(timezone.utc)
        if cutoff.tzinfo is None or cutoff > datetime.now(timezone.utc):
            raise HTTPException(422, 'Use a timezone-aware past cutoff')
    obs = StockObservation.__table__
    with engine.connect() as connection:
        rows = []
        for ticker, name in universe.benchmark_names().items():
            statement = select(prices, obs.c.observed_at).outerjoin(obs,
                (prices.c.ticker == obs.c.ticker) & (prices.c.date == obs.c.date)).where(prices.c.ticker == ticker)
            if cutoff:
                statement = statement.where(prices.c.date <= datetime.combine(closed_session(cutoff),datetime.max.time()))
            stored = connection.execute(statement.order_by(prices.c.date.desc()).limit(1500)).mappings().all()
            values = derive([dict(r) for r in eligible(stored,market_mode,cutoff)])
            record = values[0] if values else None
            rows.append({'ticker': ticker, 'name': name, 'status': 'ok' if record else 'unavailable',
                         'latest': StockRecord.model_validate(dict(record)).model_dump(by_alias=True, mode='json') if record else None})
    return {'benchmarks': rows, 'market_policy': policy(market_mode,cutoff)}


@app.get('/technical/{ticker}')
def technical_analysis(ticker: str, start: date | None = None, end: date | None = None,
                       cutoff: datetime | None = None,synthetic:bool=False,market_mode:MarketMode='retrospective',
                       stochastic:int=Query(default=14,ge=5,le=63),cci:int=Query(default=20,ge=5,le=63),
                       roc:int=Query(default=12,ge=1,le=63),pivot_window:int=Query(default=2,ge=1,le=5),
                       tolerance:float=Query(default=.02,ge=.005,le=.05)):
    from backend.technical import report
    ticker = ticker.upper()
    if ticker not in {*universe.names(engine), *universe.benchmark_names()} and not (synthetic and ticker=='DEMO' and os.getenv('DATA_MODE')=='demo'):
        raise HTTPException(status_code=404, detail='Ticker is not in the monitored universe')
    if start and end and start > end:
        raise HTTPException(status_code=422, detail='start must be on or before end')
    if cutoff and (cutoff.tzinfo is None or cutoff > datetime.now(timezone.utc)):
        raise HTTPException(status_code=422, detail='cutoff must be timezone-aware and not in the future')
    # Read stored history even when a provider is down; freshness is explicit.
    if synthetic and (ticker!='DEMO' or os.getenv('DATA_MODE')!='demo'):raise HTTPException(422,'Synthetic technical data is DEMO-only in offline mode')
    if market_mode=='strict':
        if synthetic:raise HTTPException(422,'Synthetic prices have no observation times')
        cutoff = cutoff or datetime.now(timezone.utc)
    result = report(engine, ticker, start=start, market_mode=market_mode, end=end, cutoff=cutoff,synthetic=synthetic,
                    parameters={'stochastic':stochastic,'cci':cci,'roc':roc},structure_parameters={'pivot_window':pivot_window,'tolerance':tolerance})
    result['refresh'] = market_refresh.status()
    from backend.public_demo import active as public_active
    if synthetic and not public_active():
        from backend.technical_demo import risk
        result['quantitative_context']=risk(cutoff or datetime.now(timezone.utc))
    else:
        result['quantitative_context'] = (quantitative.report(engine, as_of=result['latest']['date'],market_mode=market_mode,cutoff=cutoff)
                                        if result['latest'] else {'status': 'unavailable'})
    return result


def financial_query(ticker, period, cutoff, limit, currency):
    from backend.fundamentals import report
    ticker = ticker.upper()
    allowed = {*universe.names(engine), *universe.BENCHMARKS}
    if os.getenv('DATA_MODE') == 'demo':
        allowed.add('DEMO')
    if ticker not in allowed:
        raise HTTPException(404, 'Select a monitored equity or the synthetic DEMO company')
    if cutoff and (cutoff.tzinfo is None or cutoff > datetime.now(timezone.utc)):
        raise HTTPException(422, 'cutoff must be timezone-aware and not in the future')
    return report(engine, ticker, period=period, cutoff=cutoff, limit=limit, currency=currency)


@app.get('/fundamentals/{ticker}')
def fundamentals(ticker: str, period: Literal['annual','quarterly','ttm'] = 'ttm',
                 cutoff: datetime | None = None, limit: int = Query(default=12, ge=1, le=40),
                 currency: str = Query(default='USD', pattern='^[A-Z]{3}$')):
    return financial_query(ticker, period, cutoff, limit, currency)


@app.get('/fundamentals/{ticker}/history')
def fundamentals_history(ticker: str, period: Literal['annual','quarterly','ttm'] = 'annual',
                         cutoff: datetime | None = None, limit: int = Query(default=12, ge=1, le=40),
                         currency: str = Query(default='USD', pattern='^[A-Z]{3}$')):
    data = financial_query(ticker, period, cutoff, limit, currency)
    return {key:value for key,value in data.items() if key != 'statements'}


@app.get('/financial-statements/{ticker}')
def financial_statements(ticker: str, period: Literal['annual','quarterly','ttm'] = 'annual',
                         cutoff: datetime | None = None, limit: int = Query(default=12, ge=1, le=40),
                         currency: str = Query(default='USD', pattern='^[A-Z]{3}$')):
    return financial_query(ticker, period, cutoff, limit, currency)

# Deterministic financial services: no provider access or schema changes.
from backend.valuation_api import router as valuation_router
app.include_router(updates.router)
app.include_router(valuation_router)
from backend.filings.api import router as filing_router
app.include_router(filing_router)
from backend.screening_api import router as screening_router
app.include_router(screening_router)
from backend.sentiment.api import router as sentiment_router
app.include_router(sentiment_router)
from backend.portfolio_api import router as portfolio_router
app.include_router(portfolio_router)
