"""Real production upsert against an explicitly configured disposable PostgreSQL database."""
import os
from uuid import UUID, uuid4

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
            assert observed['observed_at'] == pd.Timestamp('2026-01-01T16:00:00Z')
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
        assert connection.scalar(select(StockObservation.observed_at)) == pd.Timestamp('2026-01-02T21:30:00Z')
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
        assert connection.scalar(select(StockObservation.observed_at)) == pd.Timestamp('2026-01-02T15:00:00Z')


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
        assert c.scalar(select(StockObservation.observed_at).order_by(StockObservation.date)) == datetime(2026,1,6,tzinfo=timezone.utc)


def test_versioned_financial_migration_baseline_and_drift(postgres_news_engine):
    from backend.migrations import upgrade, require_current
    from backend.migrations.v002_financials import Base as Financial
    from backend.models import FinancialObservation
    engine=postgres_news_engine
    Financial.metadata.drop_all(engine)
    from backend.migrations.v003_news import Base as News
    News.metadata.drop_all(engine) # simulate only frozen revision-1 tables
    from backend.migrations.v004_portfolios import Base as Portfolios
    Portfolios.metadata.drop_all(engine)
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
    assert upgrade(engine)==4
    assert upgrade(engine)==4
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


def test_private_portfolio_postgres_decimal_and_duplicate_serialization(postgres_news_engine):
    from backend import portfolio
    from concurrent.futures import ThreadPoolExecutor
    from decimal import Decimal
    engine=postgres_news_engine;account=portfolio.create(engine,{'name':'Disposable exact decimal'})
    request={'kind':'deposit','cash_amount':'10000000000000000.0123456789','currency':'USD',
        'occurred_at':'2026-01-02T00:00:00Z','idempotency_key':'exact-concurrent-deposit'}
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(lambda _:portfolio.append(engine,account['id'],request),range(2)))
    assert sum(r['replayed'] for r in results)==1
    assert portfolio.snapshot(engine,account['id'])['cash']==Decimal(request['cash_amount'])
    with engine.connect() as connection:assert len(portfolio.transactions(connection,account['id']))==1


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
        assert list(pool.map(lambda _:upgrade(engine),range(2)))==[4,4]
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


def test_explicit_legacy_checkpoint_ledger_upgrade_preserves_resume(postgres_news_engine,graph_schema):
    from backend.agents.checkpointing import execute,setup,describe,connection_for,CheckpointUnavailable
    request={'question':'Analyze Apple momentum','cutoff':'2026-01-03T00:00:00Z'}
    initial=execute(postgres_news_engine,request,schema=graph_schema,interrupt_after=['cache_lookup'])
    with connection_for(postgres_news_engine,graph_schema) as connection:
        before=connection.execute('SELECT count(*) AS n FROM checkpoints').fetchone()['n']
        connection.execute('DELETE FROM research_schema_revision WHERE version=2') # simulate the reviewed known-v1 ledger only
    with pytest.raises(CheckpointUnavailable):describe(postgres_news_engine,initial.research_id,schema=graph_schema)
    setup(postgres_news_engine,schema=graph_schema)
    with connection_for(postgres_news_engine,graph_schema) as connection:
        assert connection.execute('SELECT count(*) AS n FROM checkpoints').fetchone()['n']==before
    assert describe(postgres_news_engine,initial.research_id,schema=graph_schema)['resumable']
    completed=execute(postgres_news_engine,thread_id=initial.research_id,resume=True,schema=graph_schema)
    assert completed.research_id==initial.research_id and completed.lifecycle=='completed'


@pytest.mark.parametrize('stop',['cache_lookup','technical_analyst','synthesis'])
def test_langgraph_checkpoint_resume_and_isolation(postgres_news_engine,graph_schema,monkeypatch,stop):
    from backend.agents.checkpointing import execute,saver_for
    from backend import technical
    monkeypatch.setattr(technical,'report',lambda *a,**k:{'status':'ok','latest':{'date':'2026-01-02','rsi_14':72}})
    thread=str(uuid4())
    initial=execute(postgres_news_engine,{'question':'Analyze Apple momentum','cutoff':'2026-01-03T00:00:00Z'},
        thread_id=thread,schema=graph_schema,interrupt_after=[stop])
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


def test_checkpoint_schema_version_and_execution_guards(postgres_news_engine,graph_schema):
    from backend.agents.checkpointing import setup,execute,execution_lock,saver_for,CheckpointUnavailable,connection_for
    from backend.agents.graph import build_graph
    setup(postgres_news_engine,schema=graph_schema)  # idempotent
    thread=str(uuid4())
    with pytest.raises(CheckpointUnavailable,match='not found'):
        execute(postgres_news_engine,thread_id=thread,resume=True,schema=graph_schema)
    with execution_lock(postgres_news_engine,thread):
        with pytest.raises(CheckpointUnavailable,match='in progress'):
            execute(postgres_news_engine,thread_id=thread,resume=True,schema=graph_schema)
    result=execute(postgres_news_engine,{'question':'What does P/E mean?'},thread_id=thread,schema=graph_schema)
    with saver_for(postgres_news_engine,schema=graph_schema) as saver:
        graph=build_graph(checkpointer=saver)
        graph.update_state({'configurable':{'thread_id':thread}},{'graph_version':'incompatible'})
    with pytest.raises(CheckpointUnavailable,match='version differs'):
        execute(postgres_news_engine,thread_id=thread,resume=True,schema=graph_schema)
    with connection_for(postgres_news_engine,graph_schema) as c:
        c.execute("UPDATE research_schema_revision SET package_version='incompatible'")
    with pytest.raises(RuntimeError,match='Unsupported'):
        setup(postgres_news_engine,schema=graph_schema)


@pytest.mark.parametrize('kind',['llm','news'])
def test_durable_reservations_and_retained_limits(postgres_news_engine,kind):
    from datetime import datetime,timezone,timedelta
    from backend.agents.durability import ExecutionJournal
    from backend.agents.budgets import Budget,BudgetExceeded
    from backend.agents.state import Limits
    thread=str(uuid4());start=datetime.now(timezone.utc);limits=Limits(llm_calls=2)
    journal=ExecutionJournal(postgres_news_engine,thread)
    budget=Budget(limits,journal=journal,started_at=start)
    # Before reservation, recovery can safely reserve; after reservation, no retry.
    recovered=Budget(limits,journal=journal,started_at=start)
    recovered.reserve('news' if kind=='news' else 'technical',**{kind:True},slot='attempt:0')
    again=Budget(limits,journal=journal,started_at=start)
    with pytest.raises(BudgetExceeded,match='already reserved'):
        again.reserve('news' if kind=='news' else 'technical',**{kind:True},slot='attempt:0')
    assert getattr(again.usage,kind+'_calls')==1
    again.add_tokens(7)
    assert Budget(limits,journal=journal,started_at=start).usage.tokens==7
    with pytest.raises(ValueError,match='change limits'):
        Budget(Limits(llm_calls=1),journal=journal,started_at=start)
    expired=Budget(limits,journal=journal,started_at=start-timedelta(seconds=31))
    with pytest.raises(BudgetExceeded,match='deadline'):
        expired.reserve('technical',tool=True)


def test_checkpoint_retention_compacts_journal_atomically(postgres_news_engine,graph_schema):
    from datetime import datetime,timezone,timedelta
    from backend.agents.checkpointing import execute,saver_for,CheckpointUnavailable,execution_lock
    from backend.agents.retention import cleanup
    from backend.agents.durability import ExecutionJournal
    from backend.agents.budgets import Budget,BudgetExceeded
    from backend.agents.state import Limits
    thread=str(uuid4())
    execute(postgres_news_engine,{'question':'What does P/E mean?'},thread_id=thread,schema=graph_schema)
    future=datetime.now(timezone.utc)+timedelta(days=8)
    assert cleanup(postgres_news_engine,schema=graph_schema,now=future)['candidates']==1
    with execution_lock(postgres_news_engine,thread):
        assert cleanup(postgres_news_engine,schema=graph_schema,now=future,apply=True)['busy']==1
    assert cleanup(postgres_news_engine,schema=graph_schema,now=future,apply=True)['removed']==1
    with saver_for(postgres_news_engine,schema=graph_schema) as saver:
        assert saver.get_tuple({'configurable':{'thread_id':thread}}) is None
    with pytest.raises(CheckpointUnavailable,match='not found'):
        execute(postgres_news_engine,thread_id=thread,resume=True,schema=graph_schema)
    with pytest.raises(BudgetExceeded,match='retired'):
        Budget(Limits(),journal=ExecutionJournal(postgres_news_engine,thread),started_at=datetime.now(timezone.utc))
    assert cleanup(postgres_news_engine,schema=graph_schema,now=future,apply=True)['removed']==0


def test_checkpoint_before_validation_keeps_original_acceptance(postgres_news_engine,graph_schema):
    from datetime import datetime,timezone
    from backend.agents.checkpointing import saver_for,execute,GRAPH_VERSION
    from backend.agents.graph import build_graph
    from backend.agents.state import ResearchRequest
    identifier=str(uuid4());accepted=datetime.now(timezone.utc).isoformat()
    with saver_for(postgres_news_engine,schema=graph_schema) as saver:
        graph=build_graph(checkpointer=saver)
        graph.update_state({'configurable':{'thread_id':identifier}},
            {'request':ResearchRequest(question='What does P/E mean?').model_dump(mode='json'),
             'limits':{},'thread_id':identifier,'graph_version':GRAPH_VERSION,'accepted_at':accepted,
             'collected':{},'collection_events':{}},as_node='__start__')
    result=execute(postgres_news_engine,thread_id=identifier,resume=True,schema=graph_schema)
    assert result.started_at.isoformat()==accepted and result.analysis_cutoff.isoformat()==accepted


@pytest.mark.parametrize('crash_at',['reservation','response','specialist_checkpoint','synthesis'])
def test_provider_crash_windows_do_not_replay(postgres_news_engine,graph_schema,monkeypatch,crash_at):
    import json
    from langchain_core.messages import AIMessage
    from backend.agents import provider
    from backend.agents.checkpointing import execute
    from backend import technical
    class Crash(BaseException):pass
    physical=[]
    class Model:
        def __init__(self,**kwargs):assert kwargs['max_retries']==0
        def bind(self,**kwargs):return self
        def invoke(self,messages,**kwargs):
            context=json.loads(messages[-1].content);physical.append(context)
            if 'evidence' in context:
                item=next(e for e in context['evidence'] if e['metric']=='distance_sma_200_pct')
                payload={'findings':[{'evidence_id':item['id'],'company':'AAPL','interpretation':'above_average'}],'tool_calls':[]}
            else:
                if crash_at=='synthesis':raise Crash()
                payload={'finding_ids':[f['id'] for f in context['findings']]}
            return AIMessage(content=json.dumps(payload),usage_metadata={'input_tokens':3,'output_tokens':4,'total_tokens':7})
    monkeypatch.setenv('DATA_MODE','live');monkeypatch.setenv('RESEARCH_LLM_ENABLED','true');monkeypatch.setenv('GROQ_API_KEY','test-only')
    monkeypatch.setattr(provider,'ChatGroq',Model)
    monkeypatch.setattr(technical,'report',lambda *a,**k:{'status':'ok','latest':{'date':'2026-01-02','distance_sma_200_pct':3}})
    original_account=provider.account
    def account(engine,*,tokens=0):
        if crash_at=='reservation' and not tokens:raise Crash()
        if crash_at=='response' and tokens:raise Crash()
        return original_account(engine,tokens=tokens)
    monkeypatch.setattr(provider,'account',account)
    thread=str(uuid4())
    if crash_at=='specialist_checkpoint':
        initial=execute(postgres_news_engine,{'question':'Analyze Apple momentum'},thread_id=thread,schema=graph_schema,interrupt_after=['technical_analyst'])
        assert initial.lifecycle=='interrupted' and len(physical)==1
    else:
        with pytest.raises(Crash):execute(postgres_news_engine,{'question':'Analyze Apple momentum'},thread_id=thread,schema=graph_schema)
    monkeypatch.setattr(provider,'account',original_account)
    resumed=execute(postgres_news_engine,thread_id=thread,resume=True,schema=graph_schema)
    expected={'reservation':0,'response':1,'specialist_checkpoint':2,'synthesis':2}[crash_at]
    assert len(physical)==expected
    assert resumed.usage.llm_calls==(2 if crash_at in ('specialist_checkpoint','synthesis') else 1)
    assert resumed.lifecycle=='completed'
    assert execute(postgres_news_engine,thread_id=thread,resume=True,schema=graph_schema).model_dump()==resumed.model_dump()


@pytest.mark.parametrize('lock_key',['random','legacy_stripe_collision'])
def test_news_crash_after_physical_request_not_repeated(postgres_news_engine,graph_schema,monkeypatch,lock_key):
    import json
    from backend import news,news_cache
    from backend.agents.durability import ExecutionJournal
    from backend.agents.checkpointing import execute
    class Crash(BaseException):pass
    calls=[]
    def search(*args,**kwargs):calls.append(1);raise Crash()
    monkeypatch.setenv('DATA_MODE','live');monkeypatch.setenv('RESEARCH_LLM_ENABLED','true');monkeypatch.setenv('GROQ_API_KEY','test-only')
    monkeypatch.setenv('NEWS_ENABLED','true');monkeypatch.setenv('TAVILY_API_KEY','test-only')
    monkeypatch.setattr(news.TavilyClient,'search',search)
    thread=str(uuid4())
    if lock_key=='legacy_stripe_collision':
        stripe=lambda name:int(news_cache.digest(name)[:15],16)%64
        thread=next(str(UUID(int=i)) for i in range(10000)
                    if stripe('graph-usage:'+str(UUID(int=i)))==stripe('news-budget'))
    with pytest.raises(Crash):
        unexpected=execute(postgres_news_engine,{'question':'Analyze Apple news','domains':['news'],'cutoff':'2026-01-03T00:00:00Z'},thread_id=thread,schema=graph_schema)
        # Printed only on failure; no credentials, raw content or private DSN.
        with postgres_news_engine.connect() as connection:
            ledger=ExecutionJournal(postgres_news_engine,thread)._read(connection) or {}
        print('Durable news crash diagnostics: '+json.dumps({'route':unexpected.plan.route,
            'companies':unexpected.plan.companies,'domains':unexpected.plan.domains,'physical_calls':len(calls),
            'tools':[{'name':r.name,'status':r.status,'message':r.message} for r in unexpected.results],
            'usage':unexpected.usage.model_dump(),'journal_usage':ledger.get('usage'),
            'reserved_slots':sorted(ledger.get('slots',{})),'provider_availability':news.availability()}))
    assert calls==[1]
    with postgres_news_engine.connect() as connection:
        ledger=ExecutionJournal(postgres_news_engine,thread)._read(connection)
    assert ledger['usage']['news_calls']==1 and 'news:AAPL:tavily' in ledger['slots']
    resumed=execute(postgres_news_engine,thread_id=thread,resume=True,schema=graph_schema)
    assert calls==[1] and resumed.usage.news_calls==1
    assert resumed.status in ('partial','unavailable')
    replay=execute(postgres_news_engine,thread_id=thread,resume=True,schema=graph_schema)
    assert replay.model_dump()==resumed.model_dump() and calls==[1]


def test_cross_connection_resume_lock_and_expiry(postgres_news_engine,graph_schema):
    from datetime import datetime,timezone,timedelta
    from backend.agents.checkpointing import execute,describe,CheckpointUnavailable,saver_for
    from backend.agents.graph import build_graph
    from backend.news_cache import digest
    thread=str(uuid4());key=int(digest(['graph-execution',thread])[:15],16)
    with postgres_news_engine.connect() as c:
        c.execute(text('SELECT pg_advisory_lock(:key)'),{'key':key});c.commit()
        try:
            with pytest.raises(CheckpointUnavailable,match='in progress'):
                execute(postgres_news_engine,thread_id=thread,resume=True,schema=graph_schema)
        finally:c.execute(text('SELECT pg_advisory_unlock(:key)'),{'key':key});c.commit()
    result=execute(postgres_news_engine,{'question':'What does P/E mean?'},thread_id=thread,schema=graph_schema)
    assert describe(postgres_news_engine,thread,schema=graph_schema)['completed']
    result.started_at=datetime.now(timezone.utc)-timedelta(days=8)
    with saver_for(postgres_news_engine,schema=graph_schema) as saver:
        build_graph(checkpointer=saver).update_state({'configurable':{'thread_id':thread}},{'report_state':result.model_dump(mode='json')},as_node='final_report')
    assert describe(postgres_news_engine,thread,schema=graph_schema)['expired']
    with pytest.raises(CheckpointUnavailable,match='retention window'):
        execute(postgres_news_engine,thread_id=thread,resume=True,schema=graph_schema)


def test_prevalidation_recovery_preserves_limits_and_retention(postgres_news_engine,graph_schema,monkeypatch):
    from datetime import datetime,timezone,timedelta
    from backend.agents import graph,provider
    from backend.agents.checkpointing import execute,saver_for,describe,CheckpointUnavailable
    class Crash(BaseException):pass
    original=graph.validate_request
    def fail(state,runtime):raise Crash()
    monkeypatch.setattr(provider,'enabled',lambda:False)
    monkeypatch.setattr(graph,'validate_request',fail)
    identifier=str(uuid4())
    with pytest.raises(Crash):
        execute(postgres_news_engine,{'question':'What does P/E mean?'},thread_id=identifier,schema=graph_schema)
    monkeypatch.setattr(graph,'validate_request',original)
    with saver_for(postgres_news_engine,schema=graph_schema) as saver:
        snapshot=graph.build_graph(checkpointer=saver).get_state({'configurable':{'thread_id':identifier}})
        assert snapshot.values['limits']['llm_calls']==0
        assert 'report_state' not in snapshot.values
        graph.build_graph(checkpointer=saver).update_state({'configurable':{'thread_id':identifier}},
            {'accepted_at':(datetime.now(timezone.utc)-timedelta(days=8)).isoformat()},as_node='__start__')
    assert describe(postgres_news_engine,identifier,schema=graph_schema)['expired']
    with pytest.raises(CheckpointUnavailable,match='retention window'):
        execute(postgres_news_engine,thread_id=identifier,resume=True,schema=graph_schema)
    with saver_for(postgres_news_engine,schema=graph_schema) as saver:
        graph.build_graph(checkpointer=saver).update_state({'configurable':{'thread_id':identifier}},
            {'accepted_at':snapshot.values['accepted_at']},as_node='__start__')
    monkeypatch.setattr(provider,'enabled',lambda:True)
    resumed=execute(postgres_news_engine,thread_id=identifier,resume=True,schema=graph_schema)
    assert resumed.limits.llm_calls==0 and resumed.usage.llm_calls==0


def test_valuation_checkpoint_preserves_assumptions(postgres_news_engine, graph_schema):
    from backend.agents.checkpointing import execute
    from backend.financial_demo import seed
    seed(postgres_news_engine)
    assumptions = dict(method='fcfe',currency='USD',valuation_date='2026-01-03T00:00:00Z',
        period_end='2025-12-31',basis='hypothetical',starting_cash_flow=100.,horizon=5,
        growth_rates=[0.],discount_rate=.1,discount_rate_kind='cost_of_equity',
        terminal_growth=0.,shares_outstanding=10.)
    thread=str(uuid4())
    initial=execute(postgres_news_engine,dict(question='Analyze DEMO DCF valuation',companies=['DEMO'],
        cutoff=assumptions['valuation_date'],valuation=assumptions),thread_id=thread,
        schema=graph_schema,interrupt_after=['fundamental_analyst'])
    assert initial.lifecycle=='interrupted'
    resumed=execute(postgres_news_engine,thread_id=thread,resume=True,schema=graph_schema)
    assert resumed.request.valuation.model_dump()==initial.request.valuation.model_dump()
    assert resumed.request.cutoff==initial.request.cutoff
    from backend.agents.validation import evidence_for
    before={e.id for e in evidence_for(initial.results) if e.kind=='hypothetical'}
    after={e.id for e in resumed.evidence if e.kind=='hypothetical'}
    assert before and before==after
    assert resumed.usage.llm_calls==resumed.usage.news_calls==0
    assert execute(postgres_news_engine,thread_id=thread,resume=True,schema=graph_schema).model_dump()==resumed.model_dump()


def test_market_pilot_incremental_and_scalar_checks(postgres_news_engine, monkeypatch, tmp_path):
    import json
    import math
    from backend.models import WatchlistEntry
    from backend.market_calendar import year_schedule, market_state
    from scripts.market_pilot import run_market
    from scripts.approved_pilot import SYMBOLS

    engine = postgres_news_engine
    monkeypatch.setattr(fetch_data, 'engine', engine)
    with engine.begin() as conn:
        conn.execute(WatchlistEntry.__table__.insert(),
                     [dict(ticker=t, name=n, active=True) for t,n in SYMBOLS.items()])
    closed = market_state()['latest_completed_session']
    year = int(closed[:4])
    dates = pd.concat([year_schedule(year-1),year_schedule(year)]).loc[:closed].index[-100:]
    dates.name = 'Date'
    symbols = [*SYMBOLS,'SPY','QQQ']

    def download(ticker, **kwargs):
        close = pd.Series([100+math.sin(i/4)+i*.01+symbols.index(ticker) for i in range(len(dates))],index=dates)
        frame = pd.DataFrame({'Open':close, 'High':close+1, 'Low':close-1, 'Close':close,
            'Adj Close':close-.5, 'Dividends':0., 'Stock Splits':0., 'Volume':1000})
        return frame.loc[kwargs.get('start'):]

    monkeypatch.setattr('scripts.market_pilot.yf.download', download)
    for phase in ('initial','repeat'):
        path = tmp_path/(phase+'.json')
        run_market(engine,symbols,path)
        audit = json.loads(path.read_text())
        assert audit['logical_requests'] == 5 and audit['physical_attempts'] == 0
        for item in audit['results']:
            assert item['stored_rows'] == 100
            assert item['written_rows'] == 100 if phase == 'initial' else 0 < item['written_rows'] < 10
        assert set(audit['verification']) == set(SYMBOLS)
