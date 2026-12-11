"""Reproducible in-process fixture measurements; never live/provider performance."""
import os
os.environ.update(PYTHON_DOTENV_DISABLED='1',DATA_MODE='demo',DEPLOYMENT_MODE='local',DATABASE_URL='sqlite://',
    RESEARCH_LLM_ENABLED='false',NEWS_ENABLED='false',GROQ_API_KEY='',TAVILY_API_KEY='',RESEARCH_CHECKPOINTS_ENABLED='false')
import argparse,json,platform,resource,statistics,time
from pathlib import Path


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True);args=parser.parse_args()
    from sqlalchemy import create_engine,select,func
    from sqlalchemy.pool import StaticPool
    from fastapi.testclient import TestClient
    from backend import main as app
    from backend.models import Base,StockPrice
    from backend.migrations import upgrade
    from backend.financial_demo import seed as financial
    from backend.universe import seed
    from scripts.fetch_data import prepare_db_dataframe,add_indicators
    import pandas as pd
    engine=create_engine('sqlite://',poolclass=StaticPool,connect_args={'check_same_thread':False})
    upgrade(engine);seed(engine);financial(engine)
    for name in ('stocks_processed.csv','benchmarks_demo.csv'):
        frame=pd.read_csv('data/processed/'+name);frame['Date']=pd.to_datetime(frame['Date'])
        prepared=prepare_db_dataframe(add_indicators(frame) if name.startswith('benchmarks') else frame)
        with engine.begin() as connection:
            connection.execute(StockPrice.__table__.insert(),prepared.astype(object).where(pd.notna(prepared),None).to_dict('records'))
    app.engine=engine
    with engine.connect() as connection:count=connection.scalar(select(func.count()).select_from(StockPrice))
    started=time.perf_counter()
    with TestClient(app.app) as client:
        startup=time.perf_counter()-started;measurements={}
        workloads=[('dashboard','get','/dashboard',None),('technical','get','/technical/AAPL',None),
            ('fundamental','get','/fundamentals/DEMO?period=annual',None),('portfolio','get','/portfolio-demo',None),
            ('valuation','post','/valuation/dcf',dict(method='fcff',currency='USD',valuation_date='2026-01-03T00:00:00Z',
                period_end='2025-12-31',basis='hypothetical',starting_cash_flow=100,horizon=5,growth_rates=[0],
                discount_rate=.1,discount_rate_kind='wacc',terminal_growth=0,shares_outstanding=10,
                bridge=dict(cash=20,debt=70,nonoperating_assets=0,other_claims=0)))]
        for n in (1,3,5):workloads.append((f'screening_{n}','post','/screening/search',
            {'universe':'custom','tickers':['AAPL','AMZN','MSFT','NVDA','TSLA'][:n],'columns':['technical.rsi_14']}))
        workloads.append(('research','post','/research/analyze',{'question':'Analyze AAPL historical volatility',
            'companies':['AAPL'],'domains':['risk'],'cutoff':'2026-04-24T23:59:00Z'}))
        for label,method,path,body in workloads:
            samples=[];hits=[]
            for i in range(6):
                start=time.perf_counter();response=getattr(client,method)(path,**({'json':body} if body else {}))
                samples.append((time.perf_counter()-start)*1000)
                if response.status_code!=200:raise RuntimeError(f'{label} returned {response.status_code}: {response.text[:150]}')
                if label=='research':hits.append(response.json().get('cache_hit'))
            measurements[label]={'first_ms':samples[0],'warm_n':5,'warm_median_ms':statistics.median(samples[1:]),
                'warm_max_ms':max(samples[1:]),'research_cache_hit_flags':hits if label=='research' else None}
    report={'environment':{'python':platform.python_version(),'platform':platform.platform(),'logical_cpus':os.cpu_count(),
        'cpu_model':next((x.split(':',1)[1].strip() for x in Path('/proc/cpuinfo').read_text().splitlines() if x.startswith('model name')),None)},
        'scope':'Offline in-process TestClient + in-memory SQLite; first call then five warm calls; not TCP, browser paint, Docker, PostgreSQL load or live-provider measurements.',
        'stored_market_rows':count,'lifespan_startup_ms_excluding_imports':startup*1000,'workloads':measurements,
        'peak_process_rss_kib_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'limits':['Screening measured only 1/3/5 fixture symbols, not maximum supported 20.','Model/retrieval acceptance measured separately.','No throughput, concurrency or production SLO claim.']}
    Path(args.output).write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2));engine.dispose()


if __name__=='__main__':main()
