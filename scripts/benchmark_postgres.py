"""Offline PostgreSQL API/storage benchmark in a new random schema only."""
import os
os.environ.update(PYTHON_DOTENV_DISABLED='1',DATA_MODE='demo',DEPLOYMENT_MODE='local',DATABASE_URL='sqlite://',
    RESEARCH_LLM_ENABLED='false',NEWS_ENABLED='false',GROQ_API_KEY='',TAVILY_API_KEY='',RESEARCH_CHECKPOINTS_ENABLED='false',PORTFOLIO_LLM_ENABLED='false')
import argparse,json,platform,resource,time
from pathlib import Path
from uuid import uuid4
import numpy as np


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True)
    parser.add_argument('--samples',type=int,default=30);parser.add_argument('--sentiment-directory');args=parser.parse_args()
    if not 20<=args.samples<=100:parser.error('Use 20..100 measured samples')
    if not os.getenv('TEST_DATABASE_URL','').startswith('postgresql'):parser.error('Disposable TEST_DATABASE_URL required')
    from sqlalchemy import create_engine,text,select,func
    from fastapi.testclient import TestClient
    from backend import main as app
    from backend.public_demo import seed
    from backend.migrations import upgrade
    from backend.models import StockPrice,NewsCache
    from backend.agents import cache
    from backend.news_cache import write_cache,digest
    base=create_engine(os.environ['TEST_DATABASE_URL']);schema='perf_'+uuid4().hex;engine=None
    with base.begin() as connection:connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    try:
        engine=create_engine(base.url.update_query_dict({'options':'-csearch_path='+schema}))
        upgrade(engine);seed(engine);app.engine=engine
        timings={}
        def measure(name,work):
            started=time.perf_counter();work();first=(time.perf_counter()-started)*1000
            values=[]
            for _ in range(args.samples):
                started=time.perf_counter();work();values.append((time.perf_counter()-started)*1000)
            timings[name]={'first_ms':first,'warm_n':len(values),'median_ms':float(np.median(values)),
                'p95_ms':float(np.percentile(values,95)),'errors':0}
        from backend.portfolio_demo import database as example_database,ID,OWNER
        from backend.models import Portfolio,PortfolioTransaction
        from backend.portfolio_performance import report as portfolio_performance
        from datetime import datetime,timezone
        example=example_database()
        with example.connect() as source,engine.begin() as destination:
            for table in (Portfolio.__table__,PortfolioTransaction.__table__):
                destination.execute(table.insert(),[dict(r) for r in source.execute(select(table)).mappings()])
        example.dispose()
        measure('portfolio_postgres_service',lambda:portfolio_performance(engine,ID,owner=OWNER,benchmark='DEMO_BENCH',cutoff=datetime(2026,6,30,23,59,tzinfo=timezone.utc)))
        started=time.perf_counter()
        with TestClient(app.app) as client:
            startup=(time.perf_counter()-started)*1000
            def request(method,path,body=None):
                result=getattr(client,method)(path,**({'json':body} if body else {}))
                if result.status_code!=200:raise RuntimeError(f'Benchmark request failed: {path}, {result.status_code}')
                return result
            for name,path in [('technical','/technical/DEMO'),('fundamental','/fundamentals/DEMOL?period=annual')]:
                measure(name,lambda p=path:request('get',p))
            for count in (1,3):measure(f'screening_{count}',lambda n=count:request('post','/screening/search',
                {'universe':'custom','tickers':['DEMO','DEMOL','EDUCO'][:n],'columns':['technical.rsi_14','fundamental.net_margin']}))
            measure('valuation',lambda:request('post','/valuation/dcf',{'method':'fcff','currency':'USD','valuation_date':'2026-01-03T00:00:00Z',
                'period_end':'2025-12-31','basis':'hypothetical','starting_cash_flow':100,'horizon':5,'growth_rates':[0],
                'discount_rate':.1,'discount_rate_kind':'wacc','terminal_growth':0,'shares_outstanding':10,
                'bridge':{'cash':20,'debt':70,'nonoperating_assets':0,'other_claims':0}}))
            # Portfolio example deliberately reconstructs its separate SQLite fixture.
            measure('portfolio_separate_fixture',lambda:request('get','/portfolio-demo'))
            measure('research_offline_uncached',lambda:request('post','/research/analyze',{
                'question':'Analyze DEMO profitability','companies':['DEMO'],'domains':['fundamental'],'period':'annual','cutoff':'2026-06-30T23:59:00Z'}))
        present=digest(['storage-perf',schema]);absent=digest(['missing-storage-perf',schema])
        with engine.begin() as connection:write_cache(connection,NewsCache.__table__,present,{'synthetic':'storage-boundary-only'},time.time()+300)
        def read(key,expected):
            with cache.singleflight(engine,key) as connection:
                assert connection is not None
                assert bool(cache.read(connection,key)) is expected
        measure('research_cache_storage_hit',lambda:read(present,True));measure('research_cache_storage_miss',lambda:read(absent,False))
        if args.sentiment_directory:
            from backend.sentiment.inference import LocalSentiment
            model=LocalSentiment(args.sentiment_directory)
            measure('sentiment_one_input',lambda:model.classify(['DEMO reported higher revenue and operating profit.']))
        with engine.connect() as connection:
            rows=connection.scalar(select(func.count()).select_from(StockPrice));version=connection.scalar(text('SHOW server_version'))
        report={'scope':'Offline TestClient API with disposable PostgreSQL; sequential first call + warm samples. Cache measurements are actual SQL storage boundaries, not model-backed full report hits. Portfolio demo retains its isolated SQLite store.',
            'python':platform.python_version(),'platform':platform.platform(),'cpu':platform.processor(),'logical_cpus':os.cpu_count(),
            'postgresql':version,'market_rows':rows,'lifespan_startup_ms':startup,'samples':args.samples,'workloads':timings,
            'peak_process_rss_kib_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'limitations':['In-process transport; no concurrency or production scalability claim.','Only three synthetic monitored companies.','True model-backed full-report cache latency still requires approved provider verification.']}
        Path(args.output).write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
    finally:
        if engine:engine.dispose()
        with base.begin() as connection:connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        base.dispose()


if __name__=='__main__':main()
