from datetime import datetime, timezone
import json
import math

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from backend import screening as s
from backend.models import Base, FinancialCache
from backend.financial_data import digest, utc
from backend.financial_demo import seed

UTC=timezone.utc
NOW=datetime(2026,7,1,tzinfo=UTC)


@pytest.fixture
def engine():
    db=create_engine('sqlite://',poolclass=StaticPool,connect_args={'check_same_thread':False})
    Base.metadata.create_all(db);seed(db)
    yield db
    db.dispose()


@pytest.mark.parametrize('condition',[
    {'metric':'DROP TABLE','op':'gt','value':1},
    {'metric':'risk.beta','op':'like','value':1},
    {'metric':'risk.beta','op':'gt','value':True},
    {'metric':'risk.beta','op':'gt','value':math.inf},
    {'metric':'risk.beta','op':'gt','value':10**400},
    {'metric':'risk.beta','op':'between','value':2,'upper':1},
    {'metric':'risk.beta','op':'between','value':2},
    {'metric':'technical.breakout','op':'gt','value':True},
    {'metric':'technical.breakout','op':'eq','value':0},
    {'metric':'risk.beta','op':'lt','value':'2'},
    {'metric':'risk.beta','op':'lt','value':2,'sql':'1=1'},
])
def test_allowlist_and_type_validation(condition):
    with pytest.raises(ValidationError):s.Condition.model_validate(condition)


@pytest.mark.parametrize('specification',[
    {'sort':'random()'},{'columns':['no.metric']},{'cutoff':'2026-01-01T12:00:00'},
    {'cutoff':'2099-01-01T00:00:00Z'},{'limit':21},{'offset':21},
    {'universe':'custom'},{'tickers':['AAPL']},{'universe':'index_sp500'},
    {'sector':'Technology'},{'columns':['risk.beta']*2},
    {'universe':'custom','tickers':['aapl','AAPL']},
    {'groups':[{'conditions':[{'metric':'risk.beta','op':'lt','value':1}]*10}]*3},
])
def test_complexity_and_scope_contract(specification):
    with pytest.raises(ValidationError):s.ScreenRequest.model_validate(specification)


def test_nulls_and_explicit_groups():
    a={'metric':'risk.beta','op':'lt','value':1}
    b={'metric':'technical.breakout','op':'eq','value':False}
    values={'risk.beta':{'value':None,'reason':'zero variance'},'technical.breakout':{'value':False}}
    spec=s.ScreenRequest(groups=[{'combine':'and','conditions':[a,b]}])
    matched,explanations=s.evaluate(values,spec)
    assert not matched and not explanations[0]['passed'] and explanations[1]['passed']
    assert s.evaluate(values,s.ScreenRequest(groups=[{'combine':'or','conditions':[a,b]}]))[0]
    assert not s.compare(None,s.Condition(**b))
    for op,target,upper in [('gt',0,None),('gte',1,None),('lte',1,None),('eq',1,None),('lt',2,None),('between',0,1)]:
        assert s.compare(1,s.Condition(metric='risk.beta',op=op,value=target,upper=upper))


def test_actual_demo_combined_provenance_and_no_writes(engine):
    from sqlalchemy import event
    mutations=[]
    def watch(conn,cursor,statement,parameters,context,many):
        if statement.split()[0].lower() in ('insert','update','delete','create','drop'):mutations.append(statement)
    event.listen(engine,'before_cursor_execute',watch)
    spec=s.ScreenRequest(universe='demo',cutoff=NOW,groups=[{'conditions':[
        {'metric':'fundamental.revenue_growth_yoy','op':'gt','value':0},
        {'metric':'technical.above_sma_200','op':'eq','value':True}]}],
        columns=['technical.rsi_14','fundamental.revenue_growth_yoy','risk.beta'])
    result=s.search(engine,spec,now=NOW)
    allrows=result['rows']+result['excluded'];assert len(allrows)==1
    row=allrows[0]
    assert row['values']['technical.rsi_14']['date']=='2026-06-30'
    growth=row['values']['fundamental.revenue_growth_yoy']
    assert growth['value']>0 and growth['observation_ids'] and growth['sources']
    assert row['values']['risk.beta']['benchmark']=='DEMO_BENCH'
    assert len(result['snapshot_id'])==64 and not mutations
    json.dumps(result,default=str,allow_nan=False)
    assert result['snapshot_id']==s.search(engine,spec.model_copy(update={'limit':1}),now=NOW)['snapshot_id']


def test_historical_financial_and_price_boundaries(engine):
    old=datetime(2024,1,3,15,tzinfo=UTC)
    result=s.search(engine,s.ScreenRequest(universe='demo',cutoff=old,
        columns=['fundamental.revenue_growth_yoy','technical.rsi_14','risk.beta']),now=NOW)
    row=result['rows'][0]
    financial=row['values']['fundamental.revenue_growth_yoy']
    assert financial['period_end']<=old.date()
    assert all(utc(source['available_at'])<=old for source in financial['sources'])
    assert not any(source['end']>old.date() for source in financial['sources'])
    assert row['values']['technical.rsi_14']['date']=='2024-01-02'
    assert row['values']['technical.rsi_14']['value'] is None
    assert row['values']['risk.beta']['value'] is None
    empty=s.search(engine,s.ScreenRequest(universe='demo',cutoff=datetime(2020,1,1,tzinfo=UTC),
        columns=['fundamental.revenue_growth_yoy']),now=NOW)
    assert empty['rows'][0]['values']['fundamental.revenue_growth_yoy']['value'] is None


def test_current_quote_not_reused_at_historical_cutoff(engine):
    market={'currency':'USD','regularMarketPrice':100,'sharesOutstanding':10000000,
        'regularMarketTime':NOW.timestamp(),'provider':'yahoo','retrieved_at':NOW.isoformat()}
    with engine.begin() as connection:connection.execute(FinancialCache.__table__.insert().values(
        key=digest(['yahoo-current','DEMO']),expires_at=NOW.timestamp()+1000,payload=market))
    spec=s.ScreenRequest(universe='demo',columns=['fundamental.market_cap','fundamental.trailing_pe'])
    assert s.search(engine,spec,now=NOW)['rows'][0]['values']['fundamental.market_cap']['value']==1e9
    result=s.search(engine,spec.model_copy(update={'cutoff':NOW}),now=NOW)
    assert all(v['value'] is None for v in result['rows'][0]['values'].values())


def test_lazy_domains_stable_null_last_sort_pagination_and_no_network(engine,monkeypatch):
    calls=[]
    monkeypatch.setattr(s.universe,'names',lambda _:dict.fromkeys(['TSLA','MSFT','AAPL'],'Fixture'))
    def report(_,ticker,**kwargs):
        calls.append(ticker);return {'latest':{'date':'2026-06-30','rsi_14':None if ticker=='TSLA' else 50},'series':[]}
    monkeypatch.setattr(s.technical,'report',report)
    monkeypatch.setattr(s.fundamentals,'report',lambda *a,**k:pytest.fail('Unneeded fundamental calculation'))
    monkeypatch.setattr(s.quantitative,'report',lambda *a,**k:pytest.fail('Unneeded risk calculation'))
    spec=s.ScreenRequest(columns=['technical.rsi_14'],sort='technical.rsi_14',descending=True,limit=2)
    result=s.search(engine,spec,now=NOW)
    assert [r['ticker'] for r in result['rows']]==['AAPL','MSFT']
    assert s.search(engine,spec.model_copy(update={'offset':2}),now=NOW)['rows'][0]['ticker']=='TSLA'
    assert calls==['AAPL','MSFT','TSLA']*2
    with pytest.raises(ValueError,match='subset'):s.search(engine,{'universe':'custom','tickers':['NVDA']})


def test_history_and_live_demo_rejection(engine,monkeypatch):
    result=s.history(engine,{'screen':{'universe':'demo','columns':['technical.rsi_14']},
        'cutoffs':['2025-01-03T23:59:00Z','2024-01-03T15:00:00Z']})
    assert len(result['snapshots'])==2
    assert result['snapshots'][0]['rows'][0]['values']['technical.rsi_14']['value'] is None
    with pytest.raises(ValidationError):s.HistoryRequest(screen={},cutoffs=[NOW]*9)
    monkeypatch.setenv('DATA_MODE','live')
    with pytest.raises(ValueError,match='offline'):s.search(engine,{'universe':'demo'})


def test_presets_visible_and_valid():
    assert len(s.presets())>=9
    for preset in s.presets():
        request=s.ScreenRequest.model_validate(preset['screen'])
        assert request.groups and request.columns and 'validated strategy' in preset['description']


def test_api_and_explicit_question_routing(engine,monkeypatch):
    from backend import main
    from fastapi.testclient import TestClient
    monkeypatch.setattr(main,'engine',engine)
    monkeypatch.setenv('DEPLOYMENT_MODE','local')
    client=TestClient(main.app)
    assert client.get('/screening/metrics').status_code==200
    assert client.get('/screening/universes').json()['max_companies']==20
    assert client.post('/screening/search',json={'sort':'drop()'}).status_code==422
    spec={'universe':'demo','columns':['technical.rsi_14'],'groups':[{'conditions':[{'metric':'technical.rsi_14','op':'gte','value':0}]}]}
    response=client.post('/screening/search',json=spec)
    assert response.status_code==200 and response.json()['total_matches']==1
    response=client.post('/ask',json={'question':'Explain my matches','screening':spec})
    assert response.status_code==200 and response.json()['answer_kind']=='screening'
    assert response.json()['llm_source']=='rule'
    response=client.post('/ask',json={'question':'Which companies have positive free cash flow and relatively low trailing P/E?'})
    assert response.status_code==200 and 'numeric threshold' in response.json()['answer']
    assert client.post('/screening/history',json={'screen':spec,'cutoffs':[]}).status_code==422


def test_fixed_explicit_natural_examples():
    from backend.screening_routing import parse
    for question in ['Which monitored companies have positive revenue growth and operating margins above 15%?',
        'Which monitored stocks are above their 200-day moving average?','Find monitored companies with RSI below 30.']:
        assert parse(question).universe=='watchlist'
    assert parse('Find cheap stocks') is None


def test_nonpositive_multiple_never_passes_cheap_filter(engine,monkeypatch):
    monkeypatch.setattr(s.fundamentals,'report',lambda *a,**k:{'metrics':{'trailing_pe':{'value':-5,'unit':'ratio'}}})
    result=s.search(engine,{'universe':'demo','columns':['fundamental.trailing_pe'],
        'groups':[{'conditions':[{'metric':'fundamental.trailing_pe','op':'lt','value':10}]}]})
    assert result['total_matches']==0
    value=result['excluded'][0]['values']['fundamental.trailing_pe']
    assert value['value'] is None and 'Nonpositive' in value['reason']


def test_deadlines_and_capacity_are_explicit(engine,monkeypatch):
    from backend import main,screening_api
    from fastapi.testclient import TestClient
    monkeypatch.setattr(main,'engine',engine)
    with pytest.raises(TimeoutError):s.search(engine,{'universe':'demo'},deadline=1)
    client=TestClient(main.app)
    screening_api.slots.acquire();screening_api.slots.acquire()
    try:assert client.post('/screening/search',json={'universe':'demo'}).status_code==429
    finally:screening_api.slots.release();screening_api.slots.release()


def test_fictional_evaluation_is_reproducible():
    from scripts.evaluate_screening import evaluate
    assert json.dumps(evaluate(),sort_keys=True,default=str)==json.dumps(evaluate(),sort_keys=True,default=str)


def test_actual_early_close_excludes_future_pattern_information(engine):
    from backend.technical import report
    before=datetime(2025,11,28,17,tzinfo=UTC);after=datetime(2025,11,28,19,tzinfo=UTC)
    for cutoff,day in [(before,'2025-11-26'),(after,'2025-11-28')]:
        result=report(engine,'DEMO',synthetic=True,cutoff=cutoff,now=NOW)
        assert result['latest']['date']==day # Thanksgiving closed, Friday closes 18 UTC
        for pivot in result['analysis']['pivots']:
            assert datetime.fromisoformat(pivot['confirmation_timestamp'])<=cutoff
        for pattern in result['analysis']['patterns']:
            assert pattern['candidate_date']<=day
            if pattern['confirmation_timestamp']:assert datetime.fromisoformat(pattern['confirmation_timestamp'])<=cutoff


def test_current_screen_reuses_stored_closed_history_with_stale_warning(engine):
    from backend.models import StockPrice
    import pandas as pd
    days=s.year_schedule(2025).index[:80]
    records=[]
    for i,day in enumerate(days):
        for ticker,close in [('AAPL',100+i*.2+math.sin(i)),('SPY',100+i*.1+math.sin(i/3))]:
            records.append(dict(ticker=ticker,date=day.to_pydatetime(),open=close,high=close+1,low=close-1,close=close,volume=1000))
    with engine.begin() as connection:connection.execute(StockPrice.__table__.insert(),records)
    spec=s.ScreenRequest(universe='custom',tickers=['AAPL'],columns=['technical.rsi_14','risk.beta'])
    current=s.search(engine,spec,now=NOW)['rows'][0]
    for value in current['values'].values():
        assert value['value'] is not None and value['date']==days[-1].date().isoformat() and value['stale']
    assert any('stale' in warning for warning in current['warnings'])
    # An explicit cutoff keeps full end-session alignment rather than silently filling a gap.
    historical=s.search(engine,spec.model_copy(update={'cutoff':NOW}),now=NOW)['rows'][0]
    assert all(v['value'] is None for v in historical['values'].values())
