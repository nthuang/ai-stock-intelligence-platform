"""Deterministic fictional account in an isolated in-memory database only."""
from datetime import datetime,timezone
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from backend.models import Base,Portfolio,PortfolioTransaction,StockPrice
from backend.news_cache import digest
from backend import portfolio

ID='00000000-0000-4000-8000-000000000001'
OWNER='fictional-demo-owner'


def database():
    engine=create_engine('sqlite://',poolclass=StaticPool,connect_args={'check_same_thread':False});Base.metadata.create_all(engine)
    created=datetime(2026,1,2,tzinfo=timezone.utc)
    with engine.begin() as connection:
        connection.execute(Portfolio.__table__.insert(),{'id':ID,'owner_id':OWNER,'name':'Fictional learning account','currency':'USD',
            'created_at':created,'settings':{'flow_convention':'start_of_day'}})
        fixtures=[('deposit','2026-01-02T00:00:00Z',None,'0','0','10000','0'),
            ('buy','2026-01-02T15:00:00Z','DEMO','40','118','0','1'),
            ('deposit','2026-03-02T00:00:00Z',None,'0','0','1000','0'),
            ('dividend','2026-04-01T14:00:00Z','DEMO','0','0','25','0'),
            ('sell','2026-05-01T15:00:00Z','DEMO','5','120','0','1')]
        for index,(kind,stamp,ticker,quantity,price,cash,fees) in enumerate(fixtures):
            payload={'kind':kind,'occurred_at':stamp,'ticker':ticker,'quantity':quantity,'price':price,'cash_amount':cash,'fees':fees,'currency':'USD','notes':'Fictional fixture'}
            connection.execute(PortfolioTransaction.__table__.insert(),{'id':str(index),'portfolio_id':ID,'idempotency_key':'fixture-'+str(index),
                'fingerprint':digest(payload),'occurred_at':datetime.fromisoformat(stamp.replace('Z','+00:00')),'created_at':created,'payload':payload})
        from backend.technical_demo import frame
        prices=frame();prices=prices.loc[prices.index>='2025-12-31']
        records=[]
        from backend.public_demo import active,frames
        public_benchmark=None
        if active():
            public_benchmark=next(f for f in frames() if f.Ticker.iloc[0]=='DEMO_BENCH').set_index('Date').Close.to_dict()
        for index,(day,row) in enumerate(prices.iterrows()):
            benchmark_close=public_benchmark[day] if public_benchmark is not None else 100+index*.05
            for ticker,close in [('DEMO',row.close),('DEMO_BENCH',benchmark_close)]:
                records.append(dict(date=day.to_pydatetime(),ticker=ticker,open=close,high=close+1,low=close-1,close=close,volume=1000000))
        connection.execute(StockPrice.__table__.insert(),records)
    return engine


def snapshot(cutoff=None):
    now=datetime.now(timezone.utc)
    if cutoff and (cutoff.tzinfo is None or cutoff>now):raise ValueError('Aware nonfuture cutoff required')
    cutoff=min(cutoff or now,datetime(2026,6,30,23,59,tzinfo=timezone.utc))
    engine=database()
    try:
        from backend.portfolio_performance import report as performance
        from backend.portfolio_allocation import report as allocation
        return {**portfolio.snapshot(engine,ID,cutoff=cutoff,owner=OWNER),'synthetic':True,
            'performance':performance(engine,ID,cutoff=cutoff,owner=OWNER,benchmark='DEMO_BENCH'),
            'allocation':allocation(engine,ID,cutoff=cutoff,owner=OWNER),
            'fixture_note':'All account transactions, DEMO prices and DEMO_BENCH are fictional. Read-only; no private database was queried.'}
    finally:engine.dispose()
