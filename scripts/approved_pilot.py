"""Prepared operator pilot. CLI flags do not replace separate provider approval."""
import os
os.environ['PYTHON_DOTENV_DISABLED']='1'
import argparse,json
from datetime import datetime,timezone
from pathlib import Path
from sqlalchemy import create_engine,select,func,inspect
from sqlalchemy.engine import make_url

SYMBOLS={'AAPL':'Apple','MSFT':'Microsoft','NVDA':'Nvidia'}
KEY='operator-approved-isolated-pilot-v1'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage',required=True,choices=['init','market','facts','filings','groq','tavily','rss'])
    parser.add_argument('--database-url-env',required=True);parser.add_argument('--approved-stage')
    parser.add_argument('--model-directory');parser.add_argument('--output',required=True);args=parser.parse_args()
    if args.stage!='init' and args.approved_stage!=args.stage:parser.error('Separate operator approval required; acknowledge the exact stage')
    selected=os.environ.get(args.database_url_env,'')
    try:target=make_url(selected)
    except Exception:parser.error('Valid selected PostgreSQL pilot URL required')
    if target.get_backend_name()!='postgresql' or not (target.database or '').startswith('market_pilot_'):parser.error('Use an explicitly selected NEW market_pilot_* disposable database')
    output=Path(args.output)
    if output.exists():parser.error('Use a new output path; do not overwrite prior pilot evidence')
    os.environ.update(DATABASE_URL=selected,DATA_MODE='live',DEPLOYMENT_MODE='local',PORTFOLIO_LLM_ENABLED='false',
        RESEARCH_LLM_ENABLED='true' if args.stage=='groq' else 'false',NEWS_ENABLED='true' if args.stage=='tavily' else 'false',
        SEC_DAILY_REQUEST_LIMIT='30',RESEARCH_LLM_DAILY_LIMIT='20',NEWS_DAILY_SEARCH_LIMIT='6',RESEARCH_CHECKPOINTS_ENABLED='false')
    from backend.models import Base,FinancialCache,WatchlistEntry,Portfolio
    from backend.migrations import upgrade,require_current
    engine=create_engine(selected)
    try:
        if args.stage=='init':
            if inspect(engine).get_table_names():raise RuntimeError('Refusing initialization of a database with existing tables')
            upgrade(engine)
            with engine.begin() as connection:
                if any(connection.scalar(select(func.count()).select_from(t)) for t in Base.metadata.sorted_tables):raise RuntimeError('Refusing nonempty pilot initialization')
                connection.execute(WatchlistEntry.__table__.insert(),[{'ticker':t,'name':n,'active':True} for t,n in SYMBOLS.items()])
                connection.execute(FinancialCache.__table__.insert(),{'key':KEY,'payload':{'isolated_pilot':True},'expires_at':253402300799.})
            result={'status':'initialized','providers_contacted':False}
        else:
            require_current(engine)
            with engine.connect() as connection:
                if connection.scalar(select(FinancialCache.payload).where(FinancialCache.key==KEY))!={'isolated_pilot':True}:raise RuntimeError('Pilot marker missing')
                if set(connection.execute(select(WatchlistEntry.ticker)).scalars())!=set(SYMBOLS):raise RuntimeError('Unexpected monitored universe')
                if connection.scalar(select(func.count()).select_from(Portfolio)):raise RuntimeError('Personal portfolio records forbidden in pilot')
            result=[]
            if args.stage=='market':
                from scripts.fetch_data import fetch_ticker_data,add_indicators,upsert_to_postgres
                for ticker in [*SYMBOLS,'SPY','QQQ']:
                    frame=fetch_ticker_data(ticker);upsert_to_postgres(add_indicators(frame),target_engine=engine)
                    result.append({'ticker':ticker,'rows':len(frame),'status':'stored'})
            elif args.stage=='facts':
                from backend.financial_ingestion import refresh_company
                result=[{'ticker':t,**refresh_company(engine,t)} for t in SYMBOLS]
            elif args.stage=='filings':
                if not args.model_directory:parser.error('Provisioned pinned BGE directory required')
                from backend.filings.parsing import PinnedTokenizer
                from backend.filings.ingestion import refresh_filings
                tokenizer=PinnedTokenizer(args.model_directory)
                result=[{'ticker':t,**refresh_filings(engine,t,tokenizer,approved=True,forms=('10-K','10-Q'),limit=2)} for t in SYMBOLS]
            elif args.stage=='groq':
                from backend.agents.graph import run
                from backend.agents.state import ResearchRequest,Limits
                questions=['Analyze AAPL technical trend and momentum','Explain MSFT financial performance and profitability',
                    'What business risks does NVDA disclose in its SEC filings?','Compare AAPL and MSFT financial and technical conditions',
                    'What AAPL filing evidence should I inspect before selecting hypothetical DCF growth assumptions?',
                    'Explain MSFT reported developments using stored news','Summarize NVDA historical volatility and benchmark-relative performance']
                result=[run(engine,ResearchRequest(question=q,companies=[t for t in SYMBOLS if t in q]),limits=Limits(llm_calls=2,seconds=60)).model_dump(mode='json') for q in questions]
            else:
                from backend import news
                from backend.sentiment.observations import record
                if args.stage=='rss':
                    for ticker in SYMBOLS:
                        response=news.rss_candidates(ticker)
                        stored=record(engine,ticker,response.get('results',[]),observed_at=datetime.now(timezone.utc))
                        result.append({'ticker':ticker,'feed_status':response['status'],'observation_storage':stored})
                else:
                    # This process explicitly forbids the separately approved RSS
                    # fallback while exercising the existing Tavily/cache policy.
                    news.rss_candidates=lambda ticker:{'status':'not_approved','results':[]}
                    from backend.news_cache import get_news
                    from backend.screening import closed_session
                    day=closed_session(datetime.now(timezone.utc)).isoformat()
                    result=[{'ticker':t,**get_news(engine,t,day)} for t in SYMBOLS]
        output.write_text(json.dumps({'stage':args.stage,'results':result,'review_status':'operator review pending'},indent=2,default=str)+'\n')
        print('Pilot stage finished; inspect the selected output file. No acceptance is implied.')
    finally:engine.dispose()


if __name__=='__main__':main()
