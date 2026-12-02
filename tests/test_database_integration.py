"""Real production upsert against an explicitly configured disposable PostgreSQL database."""
import os
from uuid import uuid4

import pandas as pd
import pytest
from sqlalchemy import create_engine, func, select, text

from backend.models import Base, StockPrice, StockObservation
from scripts import fetch_data

pytestmark = pytest.mark.integration


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL", "").startswith("postgresql"),
                    reason="Set TEST_DATABASE_URL to a disposable PostgreSQL database")
def test_postgres_upsert_is_idempotent_and_updates(monkeypatch):
    # Unique schema isolates this test from existing tables and concurrent runs.
    base = create_engine(os.environ["TEST_DATABASE_URL"])
    schema = "test_" + uuid4().hex
    with base.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_engine(os.environ["TEST_DATABASE_URL"],
                           connect_args={"options": f"-csearch_path={schema}"})
    try:
        Base.metadata.create_all(engine)
        monkeypatch.setattr(fetch_data, "engine", engine)
        frame = pd.DataFrame({
            "Ticker": ["TEST"], "Date": [pd.Timestamp("2026-01-01")],
            "Open": [100.0], "High": [105.0], "Low": [99.0],
            "Close": [101.0], "Volume": [1000],
        })
        frame = fetch_data.add_indicators(frame)
        frame['Observed At'] = pd.Timestamp('2026-01-01T15:00:00Z')
        fetch_data.upsert_to_postgres(frame)
        fetch_data.upsert_to_postgres(frame)
        frame["Close"] = 102.0
        frame['Observed At'] = pd.Timestamp('2026-01-01T16:00:00Z')
        fetch_data.upsert_to_postgres(frame)
        older = frame.copy()
        older['Close'] = 99.0
        older['Observed At'] = pd.Timestamp('2026-01-01T14:00:00Z')
        with pytest.raises(ValueError, match='Older ingestion batch'):
            fetch_data.upsert_to_postgres(older)
        with engine.connect() as connection:
            assert connection.scalar(select(func.count()).select_from(StockPrice)) == 1
            row = connection.execute(select(StockPrice.__table__)).mappings().one()
            assert row["close"] == 102.0
            assert row["ma_30"] is None
            observed = connection.execute(select(StockObservation.__table__)).mappings().one()
            assert observed['ticker'] == 'TEST'
            assert observed['observed_at'].hour == 16
    finally:
        engine.dispose()
        with base.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        base.dispose()


@pytest.fixture
def postgres_news_engine():
    if not os.getenv('TEST_DATABASE_URL', '').startswith('postgresql'):
        pytest.skip('Set TEST_DATABASE_URL to a disposable PostgreSQL database')
    base = create_engine(os.environ['TEST_DATABASE_URL'])
    schema = 'test_' + uuid4().hex
    with base.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_engine(os.environ['TEST_DATABASE_URL'], connect_args={'options': f'-csearch_path={schema}'})
    try:
        Base.metadata.create_all(engine)
        yield engine
    finally:
        engine.dispose()
        with base.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        base.dispose()


def test_postgres_news_budget_cache_and_external_lock(postgres_news_engine, monkeypatch):
    from unittest.mock import Mock
    from backend import news, news_cache
    engine = postgres_news_engine
    monkeypatch.setenv('DATA_MODE', 'live')
    monkeypatch.setenv('NEWS_ENABLED', 'true')
    monkeypatch.setenv('TAVILY_API_KEY', 'test')
    monkeypatch.setenv('NEWS_DAILY_SEARCH_LIMIT', '1')
    monkeypatch.setenv('NEWS_MONTHLY_SEARCH_LIMIT', '500')
    search = Mock(return_value={'status': 'no_results', 'articles': []})
    monkeypatch.setattr(news, 'search_stock_news', search)
    # A separately held server lock simulates another process, bypassing local locks.
    key = int(news_cache.digest('news-budget')[:15], 16)
    with engine.connect() as other:
        other.execute(text('SELECT pg_advisory_lock(:key)'), {'key': key})
        other.commit()
        try:
            assert news_cache.get_news(engine, 'NVDA', '2026-01-02')['status'] == 'busy'
            search.assert_not_called()
        finally:
            other.execute(text('SELECT pg_advisory_unlock(:key)'), {'key': key})
            other.commit()
    assert news_cache.get_news(engine, 'NVDA', '2026-01-02')['status'] == 'no_results'
    engine.dispose()  # Restart the connection pool; persisted data survives.
    assert news_cache.get_news(engine, 'NVDA', '2026-01-02')['cache_hit']
    assert news_cache.get_news(engine, 'AAPL', '2026-01-02')['status'] == 'daily_limit'
    assert search.call_count == 1


def test_postgres_delivery_deduplication(postgres_news_engine):
    from backend.notifications import claim_delivery, complete_delivery
    engine = postgres_news_engine
    claim = claim_delivery(engine, '2026-01-02', 'test@example.com')
    assert claim['allowed']
    assert complete_delivery(engine, claim['key'], claim['token'])
    engine.dispose()
    assert claim_delivery(engine, '2026-01-02', 'test@example.com')['reason'] == 'already_sent'


def test_postgres_watchlist_admission_ingests_and_removal_keeps_prices(postgres_news_engine, monkeypatch):
    from backend import universe
    engine = postgres_news_engine
    monkeypatch.setenv('DATA_MODE', 'live')
    monkeypatch.setattr(universe, 'validate_provider', lambda ticker: 'Advanced Micro Devices')
    frame = pd.DataFrame({'Ticker': ['AMD'], 'Date': [pd.Timestamp('2026-01-02')],
        'Open': [100.0], 'High': [105.0], 'Low': [99.0], 'Close': [101.0], 'Volume': [1000],
        'Observed At': [pd.Timestamp('2026-01-02T21:30:00Z')]})
    monkeypatch.setattr(fetch_data, 'fetch_ticker_data', lambda ticker: frame.copy())
    universe.change(engine, 'AMD')
    engine.dispose()
    assert 'AMD' in universe.names(engine)
    with engine.connect() as connection:
        assert connection.scalar(select(StockPrice.ticker)) == 'AMD'
        assert connection.scalar(select(StockObservation.observed_at)).hour == 21
    universe.change(engine, 'AMD', remove=True)
    assert 'AMD' not in universe.names(engine)
    with engine.connect() as connection:
        assert connection.scalar(select(func.count()).select_from(StockPrice)) == 1


def test_postgres_concurrent_batches_keep_newest_observation(postgres_news_engine, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    monkeypatch.setattr(fetch_data, 'engine', postgres_news_engine)
    barrier = Barrier(2)
    frame = fetch_data.add_indicators(pd.DataFrame({
        'Date': [pd.Timestamp('2026-01-02')], 'Ticker': ['TEST'],
        'Open': [100.0], 'High': [105.0], 'Low': [99.0], 'Close': [101.0], 'Volume': [1000]}))
    def write(hour):
        batch = frame.copy()
        batch['Close'] = float(hour + 90)
        batch['Observed At'] = pd.Timestamp(f'2026-01-02T{hour}:00:00Z')
        barrier.wait(timeout=5)
        try:
            fetch_data.upsert_to_postgres(batch)
        except ValueError as exc:
            assert hour == 14 and 'Older ingestion batch' in str(exc)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(write, [14, 15]))
    with postgres_news_engine.connect() as connection:
        assert connection.scalar(select(StockPrice.close)) == 105.0
        assert connection.scalar(select(StockObservation.observed_at)).hour == 15


def test_history_upgrade_atomic_state_and_context_preservation(postgres_news_engine, monkeypatch):
    from backend.models import PriceHistoryState
    from datetime import datetime, timezone
    engine = postgres_news_engine
    # Simulate an existing volume before the additive table was introduced.
    PriceHistoryState.__table__.drop(engine)
    frame = pd.DataFrame({'Ticker':['TEST']*2,'Date':pd.to_datetime(['2026-01-02','2026-01-05']),
                          'Open':[100.,101.],'High':[102.,103.],'Low':[99.,100.],
                          'Close':[101.,102.],'Volume':[100.,110.],
                          'Observed At':[datetime(2026,1,6,tzinfo=timezone.utc)]*2})
    fetch_data.upsert_to_postgres(fetch_data.add_indicators(frame),target_engine=engine)
    Base.metadata.create_all(engine)
    Base.metadata.create_all(engine)
    frame['Backfill At']=datetime(2026,1,6,tzinfo=timezone.utc)
    frame['Coverage Start']=frame.Date.min()
    fetch_data.upsert_to_postgres(fetch_data.add_indicators(frame),target_engine=engine)
    old=frame.copy();old['Observed At']=datetime(2026,1,1,tzinfo=timezone.utc)
    with pytest.raises(ValueError,match='Older ingestion batch'):
        fetch_data.upsert_to_postgres(fetch_data.add_indicators(old),target_engine=engine)
    frame=frame.drop(columns=['Backfill At','Coverage Start'])
    frame['Context Only']=[True,False]
    frame.loc[0,'Observed At']=None
    frame.loc[0,'Close']=999.
    frame.loc[1,'Observed At']=datetime(2026,1,7,tzinfo=timezone.utc)
    fetch_data.upsert_to_postgres(fetch_data.add_indicators(frame),target_engine=engine)
    with engine.connect() as c:
        assert c.scalar(select(func.count()).select_from(StockPrice))==2
        assert c.scalar(select(StockPrice.close).order_by(StockPrice.date))==101.
        assert c.scalar(select(PriceHistoryState.coverage_start))==datetime(2026,1,2)
        assert c.scalar(select(StockObservation.observed_at).order_by(StockObservation.date)).day==6


def test_versioned_financial_migration_baseline_and_drift(postgres_news_engine):
    from backend.migrations import upgrade, require_current
    from backend.migrations.v002_financials import Base as Financial
    from backend.models import FinancialObservation
    engine=postgres_news_engine
    Financial.metadata.drop_all(engine)
    with engine.begin() as c:
        c.execute(StockPrice.__table__.insert().values(ticker='KEEP',date=pd.Timestamp('2026-01-02'),
            open=100,high=101,low=99,close=100,volume=100))
    from backend.models import WatchlistEntry, NewsCache, ResearchCache, NewsUsage, AlertDelivery, PriceHistoryState
    from backend.migrations.v001_baseline import Base as Old
    with engine.begin() as c:
        c.execute(WatchlistEntry.__table__.insert().values(ticker='KEEP',name='Preserved issuer',active=True))
        c.execute(NewsCache.__table__.insert().values(key='news',payload={'proof':'retained'},expires_at=1234.0))
        c.execute(ResearchCache.__table__.insert().values(key='research',payload={'proof':'retained'},expires_at=1234.0))
        c.execute(NewsUsage.__table__.insert().values(period='day:2026-01-02',searches=4))
        c.execute(AlertDelivery.__table__.insert().values(key='delivery',token='lease',status='sent',expires_at=1234.0))
        c.execute(StockObservation.__table__.insert().values(ticker='KEEP',date=pd.Timestamp('2026-01-02'),observed_at=pd.Timestamp('2026-01-02T22:00:00Z')))
        c.execute(PriceHistoryState.__table__.insert().values(ticker='KEEP',coverage_start=pd.Timestamp('2026-01-02'),backfilled_at=pd.Timestamp('2026-01-02T22:00:00Z')))
        before={name:[dict(row) for row in c.execute(select(table)).mappings()] for name,table in Old.metadata.tables.items()}
    assert upgrade(engine)==2
    assert upgrade(engine)==2
    require_current(engine)
    with engine.connect() as c:
        after={name:[dict(row) for row in c.execute(select(table)).mappings()] for name,table in Old.metadata.tables.items()}
    assert before==after
    with engine.connect() as c:
        assert c.scalar(select(StockPrice.ticker))=='KEEP'
        assert c.scalar(select(func.count()).select_from(FinancialObservation))==0
    with engine.begin() as c:c.execute(text('ALTER TABLE financial_observations ADD COLUMN unexpected TEXT'))
    with pytest.raises(RuntimeError,match='Incompatible columns'):upgrade(engine)
    with pytest.raises(RuntimeError,match='Incompatible columns'):require_current(engine)


def test_financial_concurrent_ingestion_is_idempotent(postgres_news_engine, monkeypatch):
    from backend.financial_ingestion import refresh_company
    from backend.models import FinancialObservation
    from test_fundamentals import sec_fixture, NOW
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    monkeypatch.setenv('DATA_MODE','live')
    monkeypatch.setenv('SEC_USER_AGENT','Market Observatory test@example.test')
    facts,sub=sec_fixture();entered=Event();release=Event()
    def fetch(url,headers):
        if 'company_tickers' in url:
            entered.set();assert release.wait(10)
            return {'0':{'ticker':'TEST','cik_str':1}}
        return facts if 'companyfacts' in url else sub
    with ThreadPoolExecutor(max_workers=2) as pool:
        future=pool.submit(refresh_company,postgres_news_engine,'TEST',now=NOW,fetch=fetch,sleep=lambda _:None)
        assert entered.wait(10)
        assert refresh_company(postgres_news_engine,'TEST',now=NOW,fetch=fetch)['status']=='busy'
        release.set();assert future.result()['status']=='ok'
    postgres_news_engine.dispose()
    assert refresh_company(postgres_news_engine,'TEST',now=NOW,fetch=lambda *a:pytest.fail('cache missed'))['cache_hit']
    with postgres_news_engine.connect() as c:
        assert c.scalar(select(func.count()).select_from(FinancialObservation))==12


def test_migration_fresh_concurrent_and_transactional(postgres_news_engine,monkeypatch):
    from backend.migrations import upgrade, require_current
    from concurrent.futures import ThreadPoolExecutor
    from backend import migrations
    engine=postgres_news_engine
    Base.metadata.drop_all(engine)  # isolated test schema only
    with pytest.raises(RuntimeError):require_current(engine)
    original=migrations.verify
    def fail_financial(connection,metadata):
        if 'financial_companies' in metadata.tables:raise RuntimeError('simulated migration failure')
        return original(connection,metadata)
    monkeypatch.setattr(migrations,'verify',fail_financial)
    with pytest.raises(RuntimeError,match='simulated'):upgrade(engine)
    from sqlalchemy import inspect
    assert inspect(engine).get_table_names()==[]
    monkeypatch.setattr(migrations,'verify',original)
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(lambda _:upgrade(engine),range(2)))==[2,2]
    require_current(engine)
    # Runtime metadata agrees with frozen revisions.
    with engine.connect() as c:original(c,Base.metadata)


def test_agent_persistent_budget_and_parallel_collection(postgres_news_engine,monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from backend.agents import provider
    from backend.agents.budgets import BudgetExceeded
    from backend.agents.graph import run
    from backend import technical,fundamentals
    engine=postgres_news_engine
    monkeypatch.setenv('RESEARCH_LLM_DAILY_LIMIT','2')
    def reserve(_):
        try:provider.account(engine);return True
        except BudgetExceeded:return False
    with ThreadPoolExecutor(max_workers=6) as pool:
        successes=sum(pool.map(reserve,range(12)))
    assert 1<=successes<=2
    barrier=Barrier(2,timeout=5)
    def technical_report(*a,**k):
        barrier.wait()
        return {'status':'ok','latest':{'date':'2026-01-02','rsi_14':55}}
    def financial_report(*a,**k):
        barrier.wait()
        return {'status':'ok','metrics':{'revenue':{'value':100,'unit':'USD'}}}
    monkeypatch.setattr(technical,'report',technical_report)
    monkeypatch.setattr(fundamentals,'report',financial_report)
    monkeypatch.setenv('RESEARCH_PARALLEL','true')
    result=run(engine,{'question':'Analyze Apple momentum and profitability'})
    assert [r.domain for r in result.results]==['technical','fundamental']
    assert all(r.status=='ok' for r in result.results)
    assert result.usage.tool_calls==2


@pytest.fixture
def graph_schema(postgres_news_engine):
    from backend.agents.checkpointing import setup
    name='graph_test_'+uuid4().hex
    setup(postgres_news_engine,schema=name)
    yield name
    # Only the test-created schema is removed; never application/live records.
    with postgres_news_engine.begin() as connection:
        connection.execute(text(f'DROP SCHEMA "{name}" CASCADE'))


def test_langgraph_checkpoint_resume_and_isolation(postgres_news_engine,graph_schema,monkeypatch):
    from backend.agents.checkpointing import execute,saver_for
    from backend import technical
    monkeypatch.setattr(technical,'report',lambda *a,**k:{'status':'ok','latest':{'date':'2026-01-02','rsi_14':72}})
    thread=str(uuid4())
    initial=execute(postgres_news_engine,{'question':'Analyze Apple momentum','cutoff':'2026-01-03T00:00:00Z'},
        thread_id=thread,schema=graph_schema,interrupt_after=['cache_lookup'])
    assert initial.lifecycle=='interrupted' and initial.research_id==thread
    resumed=execute(postgres_news_engine,thread_id=thread,resume=True,schema=graph_schema)
    assert resumed.lifecycle=='completed' and resumed.analysis_cutoff==initial.analysis_cutoff
    assert resumed.analysts and resumed.usage.tool_calls==initial.usage.tool_calls
    again=execute(postgres_news_engine,thread_id=thread,resume=True,schema=graph_schema)
    assert again.model_dump()==resumed.model_dump()
    with saver_for(postgres_news_engine,schema=graph_schema) as saver:
        data=saver.get_tuple({'configurable':{'thread_id':thread}})
        assert data and data.checkpoint['channel_values']['report_state']['research_id']==thread
        assert saver.get_tuple({'configurable':{'thread_id':str(uuid4())}}) is None
        serialized=str(data.checkpoint['channel_values'])
        assert 'ExecutionContext' not in serialized and 'GROQ_API_KEY' not in serialized


def test_langgraph_resume_does_not_repeat_ambiguous_model_request(postgres_news_engine,graph_schema,monkeypatch):
    from backend.agents.checkpointing import execute
    from backend.agents import provider
    from backend import technical
    from backend.models import NewsUsage
    class SimulatedCrash(BaseException):pass
    calls=[]
    class Model:
        def __init__(self,**kwargs):assert kwargs['max_retries']==0
        def bind(self,**kwargs):return self
        def invoke(self,*a,**k):calls.append(1);raise SimulatedCrash()
    monkeypatch.setenv('DATA_MODE','live');monkeypatch.setenv('RESEARCH_LLM_ENABLED','true');monkeypatch.setenv('GROQ_API_KEY','test-only')
    monkeypatch.setattr(provider,'ChatGroq',Model)
    monkeypatch.setattr(technical,'report',lambda *a,**k:{'status':'ok','latest':{'date':'2026-01-02','rsi_14':72}})
    thread=str(uuid4())
    with pytest.raises(SimulatedCrash):
        execute(postgres_news_engine,{'question':'Analyze Apple momentum'},thread_id=thread,schema=graph_schema)
    result=execute(postgres_news_engine,thread_id=thread,resume=True,schema=graph_schema)
    assert calls==[1] and result.usage.llm_calls==1
    assert result.analysts[0].status=='fallback' and result.analysts[0].warnings
    with postgres_news_engine.connect() as c:
        assert c.scalar(select(NewsUsage.searches).where(NewsUsage.period.like('ld:%')))==1


def test_graph_setup_is_explicit_and_schema_scoped(postgres_news_engine):
    from backend.agents.checkpointing import execute,setup,CheckpointUnavailable
    schema='graph_test_'+uuid4().hex
    with pytest.raises(CheckpointUnavailable):
        execute(postgres_news_engine,{'question':'Analyze Apple momentum'},schema=schema)
    with pytest.raises(ValueError):setup(postgres_news_engine,schema='public')
