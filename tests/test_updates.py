from datetime import datetime, timezone, timedelta
import httpx
import pytest
from sqlalchemy import create_engine, select, func

from tests.test_filing_storage import corpus_engine
from backend import updates
from backend.news import rss_candidates
from backend.models import Base, StockPrice, StockObservation, NewsObservation
from backend.refresh_accounting import Meter, Stopped, usage, save, read
from backend.refresh_market import prices, listings, session_day
from backend.market_calendar import year_schedule, session_bounds
from backend.news_cache import exclusive

NOW = datetime(2026, 12, 30, 23, tzinfo=timezone.utc)
URL = 'https://query1.finance.yahoo.com/v8/finance/chart/AAPL'


@pytest.fixture
def db(tmp_path, monkeypatch):
    db = create_engine('sqlite:///'+str(tmp_path/'updates.db'))
    Base.metadata.create_all(db)
    monkeypatch.setenv('DATA_MODE','stored')
    monkeypatch.setenv('TAVILY_API_KEY','test-only')
    monkeypatch.setenv('REFRESH_EQUITIES','AAPL,MSFT,NVDA')
    with db.begin() as c:
        c.execute(StockPrice.__table__.insert(),[dict(ticker=t,date=datetime(2026,12,29),
                  open=10,high=11,low=9,close=10,volume=100) for t in ('AAPL','MSFT','NVDA')])
    yield db
    db.dispose()


def mocked(db, handle, now=NOW):
    return Meter(db, mock=httpx.MockTransport(handle), clock=lambda: now)


def chart(req, bad=None):
    t=req.url.path.split('/')[-1]
    first=session_day(int(req.url.params['period1']))
    end=session_day(int(req.url.params['period2']))
    days=[d.date() for d in year_schedule(2026).index if first<=d.date()<end]
    n=len(days)
    meta=dict(symbol=t, exchangeName=listings()[t], currency='EUR' if t==bad else 'USD',
              instrumentType='ETF' if t in ('SPY','QQQ') else 'EQUITY', exchangeTimezoneName='America/New_York')
    ts=[int(session_bounds(str(d))[0].timestamp()) for d in days]
    q=dict(open=[10]*n,high=[11]*n,low=[9]*n,close=[10]*n,volume=[100]*n)
    result=dict(meta=meta,timestamp=ts,indicators=dict(quote=[q],adjclose=[dict(adjclose=[9.5]*n)]),
                events=dict(dividends={'id':dict(date=ts[-1],amount=.5)}))
    return httpx.Response(200,json={'chart':dict(result=[result])})


def test_incremental_and_persistent(db):
    calls=[]
    def send(req):
        calls.append(req)
        with db.connect() as c:
            assert usage(c,NOW)['yahoo']['daily']['http']==len(calls)
            assert Meter.pending(c,'yahoo')
        return chart(req)
    result=updates.run(mocked(db,send),'data',('prices',))
    assert not result['error'] and len(calls)==5
    db.dispose()
    assert prices(mocked(db,send),lambda *args:None)['added']==0
    with db.connect() as c:
        assert c.scalar(select(func.count()).select_from(StockPrice))==3+c.scalar(select(func.count()).select_from(StockObservation))
        assert not c.scalar(select(func.count()).select_from(StockObservation).where(StockObservation.observed_at<NOW))
        assert read(c,['chart','SPY','2026-12-30'])['actions'][0]['amount']==.5
        assert usage(c,NOW)['yahoo']['monthly']==dict(http=5,logical=10,responses=5,hits=5,limit=400)


@pytest.mark.parametrize('field,value,reason', [
    ('close', None, 'close missing or invalid'), ('high', 9, 'inconsistent high or low'),
    ('volume', 2.5, 'fractional volume'), ('volume', 0, 'volume missing or invalid'),
    ('adjclose', None, 'adjusted close missing or invalid'),
])
def test_invalid_bar_is_not_inserted(db, field, value, reason, monkeypatch):
    monkeypatch.setenv('REFRESH_BENCHMARKS','disabled')
    calls = []
    def send(req):
        calls.append(req.url.path)
        payload = chart(req).json()
        indicators = payload['chart']['result'][0]['indicators']
        group = 'adjclose' if field == 'adjclose' else 'quote'
        indicators[group][0][field][-1] = value
        return httpx.Response(200, json=payload)
    state = updates.run(mocked(db, send), 'data', ('prices',))
    assert len(calls) == 3 and state['status']=='failed'
    assert '2026-12-30' in state['error'] and reason in state['error']
    with db.connect() as c:
        assert c.scalar(select(func.count()).select_from(StockPrice)) == 3
        assert usage(c, NOW)['yahoo']['daily']['http'] == 3
        assert not Meter.pending(c,'yahoo')


def test_isolated_gap_and_volume_revision(db, monkeypatch):
    monkeypatch.setenv('REFRESH_EQUITIES','AAPL')
    monkeypatch.setenv('REFRESH_BENCHMARKS','disabled')
    now = NOW + timedelta(days=1)
    def incomplete(req):
        payload = chart(req).json()
        q = payload['chart']['result'][0]['indicators']['quote'][0]
        q['volume'][0] = 999
        q['close'][1] = None
        return httpx.Response(200, json=payload)
    state = updates.run(mocked(db,incomplete,now),'data',('prices',))
    assert state['status']=='partial' and state['prices_added']==1
    assert 'kept 100' in state['error'] and 'close missing' in state['error']
    with db.connect() as c:
        assert c.scalar(select(StockPrice.daily_return_pct).where(StockPrice.date==datetime(2026,12,31))) is None
    state = updates.run(mocked(db,chart,now),'data',('prices',))
    assert state['status']=='success' and state['prices_added']==1
    assert prices(mocked(db,chart,now),lambda *a:None)['added']==0
    with db.connect() as c:
        assert c.scalar(select(func.count()).select_from(StockObservation))==2
        assert c.scalar(select(func.max(StockPrice.volume)))==100


def test_bad_benchmark_isolated(db):
    state=updates.run(mocked(db,lambda req:chart(req,'QQQ')),'data',('prices',))
    assert 'currency' in state['error'] and state['status']=='partial'
    with db.connect() as c:
        assert not c.scalar(select(func.count()).select_from(StockPrice).where(StockPrice.ticker=='QQQ'))
        assert c.scalar(select(func.count()).select_from(StockPrice).where(StockPrice.ticker=='SPY'))>50


@pytest.mark.parametrize('code',[302,429,503])
def test_no_retry_or_redirect(db,code):
    calls=[]
    def handle(req):
        calls.append(1)
        return httpx.Response(code,headers={'Location':'https://example.org', 'Retry-After':'3600'})
    with pytest.raises(Stopped):mocked(db,handle).get('prices',URL)
    if code!=302:
        with pytest.raises(Stopped):mocked(db,handle).get('prices',URL)
    assert len(calls)==1


def test_uncertainty(db):
    def fail(req):raise httpx.ReadTimeout('secret')
    with pytest.raises(Stopped,match='incomplete'):mocked(db,fail).get('prices',URL)
    db.dispose()
    with pytest.raises(Stopped,match='Unresolved'):mocked(db,pytest.fail).get('prices',URL)
    with db.connect() as c:
        assert usage(c,NOW)['yahoo']['daily']['http']==1 and Meter.pending(c,'yahoo')


def test_overlapping_kill_and_limits(db,monkeypatch):
    with exclusive(db,'ordinary-refresh-job'):
        with pytest.raises(Stopped):updates.run(mocked(db,pytest.fail),'data',('prices',))
    monkeypatch.setenv('YAHOO_DAILY_REQUEST_LIMIT','1')
    monkeypatch.setenv('YAHOO_MONTHLY_REQUEST_LIMIT','1')
    mocked(db,lambda _:httpx.Response(200)).get('prices',URL)
    for now in (NOW,NOW+timedelta(days=1)):
        with pytest.raises(Stopped,match='limit'):mocked(db,pytest.fail,now).get('prices',URL)
    with db.begin() as c:save(c,'control',dict(killed=True))
    with pytest.raises(Stopped,match='stopped'):mocked(db,pytest.fail).logical('prices')


def test_tavily_weekend_dedup_and_cache(db,monkeypatch):
    monkeypatch.setenv('REFRESH_EQUITIES','NVDA')
    calls=[]
    def send(req):
        calls.append(req)
        assert req.method=='POST' and req.url.host=='api.tavily.com'
        row=dict(title='Nvidia launches new chips',content='Nvidia announces new products.',
                 url='https://example.org/nvidia',published_date='2026-12-27T16:00:00Z')
        return httpx.Response(200,json={'results':[row,row]})
    for _ in range(2):
        state=updates.run(mocked(db,send),'news',('news',))
        assert not state['error']
    assert len(calls)==1
    monkeypatch.setattr(updates,'engine',db)
    monkeypatch.setattr(updates,'utcnow',lambda:NOW)
    assert updates.recent_news('NVDA')['articles'][0]['provider']=='tavily'
    with db.connect() as c:
        assert c.scalar(select(func.count()).select_from(NewsObservation))==1
        assert usage(c,NOW)['tavily']['daily']['hits']==1


def test_quote_bootstrap(db,monkeypatch):
    monkeypatch.setenv('REFRESH_EQUITIES','AAPL,MSFT')
    calls=[]
    def send(req):
        calls.append(req.url.path)
        if len(calls)==1:return httpx.Response(404,headers={'set-cookie':'A=test; Domain=.yahoo.com; Path=/'})
        if len(calls)==2:return httpx.Response(200,text='token')
        row=dict(symbol=req.url.params['symbols'],quoteType='EQUITY',currency='USD',exchange='NMS',
                 regularMarketPrice=50,sharesOutstanding=1000,regularMarketTime=int(NOW.timestamp())-7200)
        return httpx.Response(200,json={'quoteResponse':dict(result=[row])})
    state=updates.run(mocked(db,send),'data',('snapshots',))
    assert not state['error'] and len(calls)==4
    with db.connect() as c:
        assert usage(c,NOW)['yahoo']['daily']['http']==4


def test_protected_controls(db,monkeypatch):
    from fastapi.testclient import TestClient
    from backend.main import app
    monkeypatch.setenv('RESEARCH_API_KEY','test')
    monkeypatch.setattr(updates,'engine',db)
    client=TestClient(app)
    assert client.post('/updates/data').status_code==403
    assert client.post('/updates/data',headers={'X-Research-Key':'test'}).status_code==409
    assert not client.get('/updates').json()['enabled']
    assert updates.next_run(datetime(2026,12,25,23,tzinfo=timezone.utc)).startswith('2026-12-28T23:15')
    assert updates.next_run(datetime(2026,7,6,21,tzinfo=timezone.utc)).startswith('2026-07-06T22:15')
    assert updates.next_run(datetime(2026,12,25,23,15,tzinfo=timezone.utc)).startswith('2026-12-28T23:15')


def test_single_approval_and_schedule(monkeypatch, db):
    monkeypatch.setattr(updates,'engine',db)
    monkeypatch.setattr(updates,'writer',lambda:db)
    monkeypatch.setenv('REFRESH_TRANSPORT','enabled')
    monkeypatch.setenv('REFRESH_SOURCES','prices')
    monkeypatch.setenv('REFRESH_APPROVAL','fixture')
    calls=[]
    monkeypatch.setattr(updates,'refresh_source',lambda *args:calls.append('prices'))
    assert updates.update('data')['ok']
    from fastapi import HTTPException
    with pytest.raises(HTTPException):updates.update('data')
    with pytest.raises(HTTPException):updates.update('enable')
    monkeypatch.setenv('REFRESH_SCHEDULE','enabled')
    monkeypatch.setattr(updates,'utcnow',lambda:NOW+timedelta(minutes=16))
    updates.update('enable')
    assert updates.status()['auto']
    with db.begin() as c:save(c,'control',{'auto':True,'next':'2020-01-01'})
    updates.tick()
    updates.tick()
    assert len(calls)==2
    updates.update('stop')
    assert not updates.status()['auto']
    assert not updates.status()['data']


def test_paginated_response_and_unsupported_endpoint(db):
    calls=[]
    def handle(req):
        calls.append(req)
        return httpx.Response(200,headers={'link':'next'})
    m=mocked(db,handle)
    with pytest.raises(Stopped):m.get('prices','https://example.org')
    with pytest.raises(Stopped):m.get('prices',URL)
    with pytest.raises(Stopped):m.get('prices',URL)
    assert len(calls)==1


def test_configured_stock_and_fallback(monkeypatch,db):
    monkeypatch.setenv('REFRESH_EQUITIES','AMZN')
    monkeypatch.setenv('REFRESH_RSS','enabled')
    # Exercise the actual fallback parser against MockTransport, overriding the default offline stub.
    monkeypatch.setattr('backend.news.rss_candidates', rss_candidates)
    calls=[]
    def handle(req):
        calls.append(req.url.host)
        if req.url.host=='api.tavily.com':return httpx.Response(200,json=dict(results=[]))
        return httpx.Response(200,content=b'<rss><channel></channel></rss>')
    state=updates.run(mocked(db,handle),'news',('news',))
    assert not state['error']
    assert calls==['api.tavily.com','feeds.finance.yahoo.com']
    assert 'AMZN' in listings()


def test_new_listing_requires_matched_metadata_before_watchlist_addition(db,monkeypatch):
    from backend import universe
    universe.seed(db)
    existing=universe.names(db)
    monkeypatch.setenv('REFRESH_EXTRA_EQUITY','AMD:NMS:Advanced Micro Devices')
    monkeypatch.setenv('REFRESH_EQUITIES','AMD')
    state=updates.run(mocked(db,lambda req:chart(req,'AMD')),'data',('prices',))
    assert state['error'] and universe.names(db)==existing
    state=updates.run(mocked(db,chart),'data',('prices',))
    assert not state['error']
    assert universe.names(db)=={**existing,'AMD':'Advanced Micro Devices'}
    with pytest.raises(Stopped,match='ticker'):
        mocked(db,pytest.fail).get('prices',URL)


def test_postgres_meter_and_price_replay(corpus_engine,monkeypatch):
    db,_=corpus_engine
    monkeypatch.setenv('DATA_MODE','stored')
    monkeypatch.setenv('REFRESH_EQUITIES','AAPL,MSFT,NVDA')
    with db.begin() as c:
        c.execute(StockPrice.__table__.insert(),[dict(ticker=t,date=datetime(2026,12,29),
                  open=10,high=11,low=9,close=10,volume=100) for t in ('AAPL','MSFT','NVDA')])
    test_incremental_and_persistent(db)
    with db.connect() as c:
        assert read(c,'job')['last_success']==NOW.isoformat()
        assert not Meter.pending(c,'yahoo')


@pytest.mark.parametrize('day,ts,bar,expected',[
    (30,1798641000,[342.42999267578125,343.17999267578125,338.1199951171875,None,27437720],
     '2026-12-30: close missing or invalid'),
    (18,1797604200,[331.7200012207031,338.79998779296875,326.3299865722656,337.760009765625,146206200],
     'Overlap changed'),
])
def test_december_aapl_capture(day,ts,bar,expected):
    # Individual sessions from the single December 30 diagnostic, no interpolation.
    import json
    from backend.refresh_market import parse_chart, FIELDS, session_day
    d=datetime(2026,12,day).date()
    assert session_day(ts)==d
    result=dict(meta=dict(symbol='AAPL',instrumentType='EQUITY',currency='USD',exchangeName='NMS',
                          exchangeTimezoneName='America/New_York'),timestamp=[ts],
                indicators=dict(quote=[{k:[v] for k,v in zip(FIELDS,bar)}],adjclose=[dict(adjclose=[bar[3]])]))
    previous={**dict(zip(FIELDS,bar)), 'volume':146100300} if day==18 else None
    with pytest.raises(Stopped, match=expected):
        parse_chart(json.dumps(dict(chart=dict(result=[result]))),'AAPL',d,d,previous)


def test_uncertain_yahoo_does_not_block_news_or_sec(db,monkeypatch):
    calls=[]
    def send(req):
        calls.append(req.url.host)
        if len(calls)==1:raise httpx.ReadTimeout('timeout')
        return httpx.Response(200,json={'results':[]})
    def source(meter,name,progress):
        if name=='prices':meter.get('prices',URL)
        if name=='statements':meter.get('statements','https://www.sec.gov/files/company_tickers.json')
        if name=='news':meter.get('search','https://api.tavily.com/search',data={'query':'test'})
    monkeypatch.setattr(updates,'refresh_source',source)
    state=updates.run(mocked(db,send),'scheduled',('prices','statements','news'))
    assert set(state['errors'])=={'prices'} and set(state['freshness'])=={'statements','news'}
    assert calls==['query1.finance.yahoo.com','www.sec.gov','api.tavily.com']
    with pytest.raises(Stopped,match='Unresolved'):mocked(db,send).get('prices',URL)
    state=updates.run(mocked(db,send),'news',('news',))
    assert state['batch_ok'] and 'prices' in state['errors']


def test_generic_price_and_news_indexes_are_not_individual_stories():
    from backend.news import is_article
    for title in ['Microsoft (MSFT) Stock Price, News & Analysis','Apple News Today | AAPL Stock News - Investing.com AU',
                  'NVDA News Today | Why did NVIDIA stock go up today?']:
        assert not is_article('https://example.com/index',title)
    assert not is_article('https://example.com/article','Nvidia Stock: Wall Street Sees 61% Upside')
    assert is_article('https://example.com/article','Nvidia announces new chip')
    assert not is_article('https://www.youtube.com/watch','Nvidia announces new chip')


def test_advanced_cost_and_shared_credit_cap(db,monkeypatch):
    import json
    monkeypatch.setenv('REFRESH_EQUITIES','NVDA')
    monkeypatch.setenv('TAVILY_SEARCH_DEPTH','advanced')
    monkeypatch.setenv('NEWS_MAX_RESULTS','10')
    monkeypatch.setenv('TAVILY_MONTHLY_CREDITS','3')
    calls=[]
    def send(req):
        body=json.loads(req.content)
        calls.append(body['search_depth'])
        if len(calls)==2:
            assert body['topic']=='news' and body['max_results']==10
            assert not body['include_raw_content'] and not body['auto_parameters']
            with db.connect() as c:
                assert usage(c,NOW)['tavily']['monthly']['credits']==3
        return httpx.Response(200,json={'results':[]})
    url='https://api.tavily.com/search'
    mocked(db,send).get('search',url,data={'search_depth':'basic'})
    for action in ('scheduled','news'):
        assert updates.run(mocked(db,send),action,('news',))['batch_ok']
    db.dispose()
    with pytest.raises(Stopped,match='credit'):
        mocked(db,send).get('search',url,data={'search_depth':'advanced'})
    with db.connect() as c:
        m=usage(c,NOW)['tavily']['monthly']
        assert (m['basic'],m['advanced'],m['credits'],m['hits'])==(1,1,3,1)
    assert calls==['basic','advanced']


def test_news_schedule_weekend_restart_and_expansion(db,monkeypatch):
    from backend.models import WatchlistEntry
    monkeypatch.setenv('TAVILY_SEARCH_DEPTH','advanced')
    monkeypatch.setenv('NEWS_FOLLOW_WATCHLIST','enabled')
    monkeypatch.setenv('REFRESH_SOURCES','prices,news,sentiment')
    fri=datetime(2026,12,4,23,16,tzinfo=timezone.utc)
    with db.begin() as c:
        plan,jobs=updates.plan(c,fri)
        assert not jobs and plan['next']==(fri+timedelta(hours=6)).isoformat()
        sat=fri+timedelta(hours=12)
        plan,jobs=updates.plan(c,sat,plan)
        assert jobs==('news','sentiment')
        assert not updates.plan(c,sat,plan)[1]
        assert len(updates.news_symbols(c))==3
        c.execute(WatchlistEntry.__table__.insert(),[dict(ticker=t,name=t,active=True)
                  for t in ('AAPL','MSFT','NVDA','AMZN')])
        missed=sat+timedelta(days=7)
        new,jobs=updates.plan(c,missed,plan)
        assert jobs==('news','sentiment') and new['next']>(missed+timedelta(hours=6)).isoformat()
        assert not updates.plan(c,missed,new)[1]
        assert len(updates.news_symbols(c))==4
        for n in range(3,21):
            at=datetime(2027,1,1,tzinfo=timezone.utc)
            end=datetime(2027,2,1,tzinfo=timezone.utc)
            used=0
            while at<end:
                after=updates.next_news(at,n,dict(credits=used,credit_limit=900),reserving=True)
                used+=2*n
                at=datetime.fromisoformat(after)
            assert used<=900
            if n==3:assert used==744


def test_statement_count_and_filing_list():
    updates.require_ok(dict(status='ok',filings=69,observations=3719))
    with pytest.raises(Stopped):
        updates.require_ok(dict(status='ok',filings=[dict(status='failed')]))


def test_two_clocks_survive_failed_market_and_restart(db,monkeypatch):
    monkeypatch.setattr(updates,'writer',lambda:db)
    monkeypatch.setattr(updates,'engine',db)
    monkeypatch.setenv('REFRESH_SCHEDULE','enabled')
    monkeypatch.setenv('REFRESH_TRANSPORT','enabled')
    monkeypatch.setenv('REFRESH_SOURCES','prices,news')
    monkeypatch.setenv('REFRESH_BENCHMARKS','disabled')
    monkeypatch.setenv('TAVILY_SEARCH_DEPTH','advanced')
    now=[datetime(2026,12,30,17,15,tzinfo=timezone.utc)]
    monkeypatch.setattr(updates,'utcnow',lambda:now[0])
    calls=[]
    def simulate(request):
        calls.append(request.url.host)
        if request.method=='GET':
            return httpx.Response(429)
        return httpx.Response(200,json=dict(results=[]))
    monkeypatch.setattr(httpx,'HTTPTransport',lambda **kw:httpx.MockTransport(simulate))
    updates.update('enable')
    updates.tick()
    assert not calls
    now[0]+=timedelta(hours=6)
    updates.tick()
    assert calls==['query1.finance.yahoo.com']+['api.tavily.com']*3
    db.dispose()
    updates.tick()
    assert updates.status()['auto'] and len(calls)==4
    assert updates.status()['usage']['tavily']['monthly']['credits']==6
    updates.update('disable')
    now[0]+=timedelta(days=2)
    updates.tick()
    assert len(calls)==4


def test_ordinary_statement_ingestion_appends_and_replays(db,monkeypatch):
    from tests.test_fundamentals import sec_fixture
    from backend.models import FinancialObservation, FinancialFiling
    from backend.financial_data import utc
    import copy
    monkeypatch.setenv('SEC_USER_AGENT','Synthetic application test@example.invalid')
    monkeypatch.setenv('REFRESH_EQUITIES','MSFT')
    facts,subs=sec_fixture()
    calls=[]
    def send(req):
        calls.append(req.url.path)
        payload={'0':{'ticker':'MSFT','cik_str':1}} if 'company_tickers' in req.url.path else (
            facts if 'companyfacts' in req.url.path else subs)
        return httpx.Response(200,json=payload)
    def run_at(day):
        state=updates.run(mocked(db,send,NOW+timedelta(days=day)),'data',('statements',))
        assert state['batch_ok'],state['error']
        with db.connect() as c:
            return {r['id']:dict(r) for r in c.execute(select(FinancialObservation.__table__)).mappings()}
    before=run_at(0)
    assert len(before)==12
    tag='RevenueFromContractWithCustomerExcludingAssessedTax'
    items=copy.deepcopy(facts['facts']['us-gaap'][tag]['units']['USD'])
    items.append(dict(start='2025-10-01',end='2025-12-31',val=190,accn='0000000001-26-000002',
                      filed='2026-02-01',form='10-Q',fy=2026,fp='Q1'))
    facts['facts']['us-gaap'][tag]['units']['USD']=items
    for key,value in dict(accessionNumber='0000000001-26-000002',filingDate='2026-02-01',
            acceptanceDateTime='2026-02-01T18:30:00Z',reportDate='2025-12-31',form='10-Q').items():
        subs['filings']['recent'][key].append(value)
    after=run_at(2)
    assert all(after[k]==v for k,v in before.items())
    extra,=after.keys()-before.keys()
    assert utc(after[extra]['available_at'])==datetime(2026,2,1,18,30,tzinfo=timezone.utc)
    assert utc(after[extra]['retrieved_at'])==NOW+timedelta(days=2)
    assert run_at(4)==after and len(calls)==9
    with db.connect() as c:
        assert c.scalar(select(func.count()).select_from(FinancialFiling))==2


def test_pending_schedules_preserved_and_no_implicit_financial_requests(db,monkeypatch):
    monkeypatch.setenv('REFRESH_SOURCES','prices,news,sentiment,snapshots,statements,filings')
    monkeypatch.setenv('REFRESH_ROLE','observatory_refresh')
    assert updates.selected('data')==('prices',)
    assert updates.selected('news')==('news','sentiment')
    now=datetime(2026,12,31,7,20,tzinfo=timezone.utc)
    old=dict(market='2026-12-31T23:15:00+00:00',news='2026-12-31T13:06:28+00:00')
    with db.connect() as c:
        p,jobs=updates.plan(c,now,dict(due=old))
        assert not jobs and all(p['due'][k]==v for k,v in old.items())
        assert p['due']['valuation']=='2027-01-01T01:00:00+00:00'
        assert p['due']['sec']=='2027-01-01T02:00:00+00:00'
        at=datetime(2027,1,1,1,tzinfo=timezone.utc)
        p,jobs=updates.plan(c,at,p)
        assert 'snapshots' in jobs and 'statements' not in jobs
        p,jobs=updates.plan(c,at+timedelta(hours=1),p)
        assert jobs==('statements','filings')
        assert not updates.plan(c,at+timedelta(hours=1),p)[1]
        assert updates.next_run(datetime(2026,7,1,20,tzinfo=timezone.utc),'valuation').startswith('2026-07-02T00:00')


def test_daily_checks_only_download_facts_for_new_reports(db,monkeypatch):
    from tests.test_fundamentals import sec_fixture
    from backend.models import FinancialCompany,FinancialObservation
    monkeypatch.setenv('REFRESH_EQUITIES','AAPL')
    monkeypatch.setenv('SEC_USER_AGENT','Synthetic test fixture@example.invalid')
    monkeypatch.setenv('FILING_MODEL_DIRECTORY','not-needed')
    with db.begin() as c:
        c.execute(FinancialCompany.__table__.insert(),dict(ticker='AAPL',cik='0000000001',
            name='Test',provider='sec',synthetic=False,retrieved_at=NOW))
    facts,subs=sec_fixture()
    subs['filings']['recent']['primaryDocument']=['test.htm']
    calls=[]
    def send(req):
        calls.append(req.url.path)
        return httpx.Response(200,json=facts if 'companyfacts' in req.url.path else subs)
    assert updates.run(mocked(db,send),'scheduled',('statements',))['batch_ok']
    with db.begin() as c:
        queue=read(c,['new-documents','AAPL'])
        assert list(queue)==['0000000001-25-000001']
        save(c,['new-documents','AAPL'],{})
        assert c.scalar(select(func.count()).select_from(FinancialObservation))==12
    later=NOW+timedelta(hours=23)
    assert updates.run(mocked(db,send,later),'scheduled',('statements','filings'))['batch_ok']
    assert len(calls)==3 and 'submissions' in calls[2]
    with db.connect() as c:
        assert not read(c,['new-documents','AAPL'])
        assert c.scalar(select(func.count()).select_from(FinancialObservation))==12


def test_document_quota_is_reserved_separately(db):
    url='https://www.sec.gov/Archives/edgar/data/1/000000000126000001/a.htm'
    for day in range(4):
        now=datetime(2026,12,1+day,tzinfo=timezone.utc)
        m=mocked(db,lambda req:httpx.Response(200,content=b'<html>test</html>'),now)
        for _ in range(3):
            m.get('filings',url)
        with pytest.raises(Stopped,match='document allowance'):
            m.get('filings',url)
    m=mocked(db,lambda req:httpx.Response(200,json={}),NOW)
    with pytest.raises(Stopped,match='document allowance'):
        m.get('filings',url)
    m.get('statements','https://data.sec.gov/submissions/CIK0000320193.json')
    with db.connect() as c:
        month=usage(c,NOW)['sec']['monthly']
        assert month['http']==13 and month['documents']==12


def test_valuation_requires_current_close_and_reuses_eligible_quote(db,monkeypatch):
    monkeypatch.setenv('REFRESH_BENCHMARKS','disabled')
    monkeypatch.setenv('REFRESH_EQUITIES','AAPL,MSFT')
    calls=[]
    def send(req):
        calls.append(req.url.path)
        if len(calls)==1:return httpx.Response(404,headers={'set-cookie':'A=test; Domain=.yahoo.com; Path=/'})
        if len(calls)==2:return httpx.Response(200,text='token')
        row=dict(symbol=req.url.params['symbols'],quoteType='EQUITY',currency='USD',exchange='NMS',
                 regularMarketPrice=10,sharesOutstanding=1000,regularMarketTime=int(NOW.timestamp())-7200)
        return httpx.Response(200,json={'quoteResponse':dict(result=[row])})
    with db.begin() as c:
        c.execute(StockPrice.__table__.insert(),dict(ticker='AAPL',date=datetime(2026,12,30),
                  open=10,high=11,low=9,close=10,volume=100))
    for i in range(2):
        state=updates.run(mocked(db,send),'scheduled',('snapshots',))
        assert 'MSFT has no validated close' in state['error']
    assert len(calls)==3
