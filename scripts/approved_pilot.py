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
PILOT_CIKS={'AAPL':'0000320193','MSFT':'0000789019','NVDA':'0001045810'}
DOCUMENTS = {
    'AAPL': [('0000320193-26-000026','10-K','aapl-20260926.htm'),
             ('0000320193-26-000020','10-Q','aapl-20260627.htm')],
    'MSFT': [('0001193125-26-436133','10-Q','msft-20260930.htm'),
             ('0001193125-26-323660','10-K','msft-20260630.htm')],
    'NVDA': [('0001045810-26-000101','10-Q','nvda-20261025.htm'),
             ('0001045810-26-000075','10-Q','nvda-20260726.htm')],
}


def run_documents(engine, tokenizer, output):
    import httpx
    from backend.filings.ingestion import primary_url, refresh_filings, sec_transport
    from backend.models import FinancialCompany
    from sqlalchemy import select
    results, dispatches = [], []
    with engine.connect() as conn:
        if dict(conn.execute(select(FinancialCompany.ticker,FinancialCompany.cik)).all()) != PILOT_CIKS:
            raise RuntimeError('Unexpected company identity')
    try:
        for ticker, cik in PILOT_CIKS.items():
            approved = {acc:(form,primary_url(cik,acc,name)) for acc,form,name in DOCUMENTS[ticker]}
            urls = {url for form,url in approved.values()}
            urls.add(f'https://data.sec.gov/submissions/CIK{cik}.json')

            def audited(url, headers):
                if url not in urls or url in dispatches:
                    raise RuntimeError('Unapproved or repeated resource')
                dispatches.append(url)
                try:
                    return sec_transport(url, headers)
                except httpx.HTTPStatusError as exc:
                    if exc.response.status_code in (403,429):
                        raise  # persist provider cooldown in cached_sec
                    raise RuntimeError('SEC document request failed') from None
                except httpx.HTTPError:
                    raise RuntimeError('SEC document transport failed') from None

            result = refresh_filings(engine,ticker,tokenizer,approved=True,forms=('10-K','10-Q'),
                                     limit=2,fetch=audited,approved_documents=approved)
            results.append(result)
            if (result['status'] != 'ok' or len(result['filings']) != 2 or
                any(row['status'] not in ('indexed','unchanged') for row in result['filings'])):
                raise RuntimeError('Filing pilot stopped. Inspect artifact and budget before proceeding.')
    finally:
        output.write_text(json.dumps(dict(stage='filings',results=results,dispatches=dispatches,
            logical_reads=len(set(dispatches)),physical_attempts=len(dispatches)),indent=2)+'\n')


def run_facts(engine, output, *, fetch=None, sleep=None):
    """Constrain cold reads to one mapping and two JSON resources per issuer."""
    from backend.financial_ingestion import refresh_company, transport
    from backend.financial_data import cik_for
    mapping = 'https://www.sec.gov/files/company_tickers.json'
    allowed = {mapping: None}
    for cik in PILOT_CIKS.values():
        for path in ('api/xbrl/companyfacts', 'submissions'):
            allowed[f'https://data.sec.gov/{path}/CIK{cik}.json'] = cik
    attempts = []
    completed = set()
    results = []

    def audited(url, headers):
        if url not in allowed or url in completed or attempts.count(url) >= 3:
            raise RuntimeError('Unexpected SEC pilot dispatch')
        attempts.append(url)
        payload = (fetch or transport)(url, headers)
        if not isinstance(payload, dict):
            raise ValueError('Unexpected SEC payload')
        if url == mapping:
            for ticker, expected in PILOT_CIKS.items():
                matches = [row for row in payload.values() if isinstance(row, dict)
                           and str(row.get('ticker', '')).upper() == ticker]
                if len(matches) != 1 or cik_for(ticker, payload) != expected:
                    raise ValueError('Unexpected SEC mapping')
        elif str(payload.get('cik', '')).zfill(10) != allowed[url]:
            raise ValueError('Unexpected SEC issuer')
        completed.add(url)
        return payload

    try:
        for ticker in SYMBOLS:
            result = refresh_company(engine, ticker, fetch=audited, **({'sleep':sleep} if sleep else {}))
            results.append({'ticker':ticker, **result})
            if result['status'] != 'ok':
                raise RuntimeError('SEC pilot stopped. Review the private artifact and budget before doing anything further.')
    finally:
        output.write_text(json.dumps(dict(stage='facts', results=results, logical_reads=len(set(attempts)),
            physical_attempts=len(attempts), dispatches=attempts, review_status='operator review pending'), indent=2)+'\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage',required=True,choices=['init','market','snapshots','facts','filings','groq','tavily','rss'])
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
                members = dict(connection.execute(select(WatchlistEntry.ticker, WatchlistEntry.active)).all())
                if set(members) != set(SYMBOLS) or not all(members.values()):
                    raise RuntimeError('Unexpected monitored universe')
                if connection.scalar(select(func.count()).select_from(Portfolio)):raise RuntimeError('Personal portfolio records forbidden in pilot')
            result=[]
            if args.stage=='market':
                from scripts.market_pilot import run_market
                run_market(engine, [*SYMBOLS,'SPY','QQQ'], output)
                return
            elif args.stage=='snapshots':
                from scripts.snapshot_pilot import run_snapshots
                run_snapshots(engine, output)
                return
            elif args.stage=='facts':
                run_facts(engine, output)
                return
            elif args.stage=='filings':
                if not args.model_directory:parser.error('Provisioned pinned BGE directory required')
                from backend.filings.parsing import PinnedTokenizer
                tokenizer=PinnedTokenizer(args.model_directory)
                run_documents(engine, tokenizer, output)
                return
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
