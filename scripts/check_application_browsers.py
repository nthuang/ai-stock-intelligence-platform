"""Run offline browser harnesses in a fresh random disposable application schema."""
import os
os.environ['PYTHON_DOTENV_DISABLED']='1'
os.environ['DATA_MODE']='demo'
os.environ['RESEARCH_LLM_ENABLED']='false'
os.environ['NEWS_ENABLED']='false'
os.environ['GROQ_API_KEY']=''
os.environ['TAVILY_API_KEY']=''
import argparse
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from uuid import uuid4
from urllib.request import urlopen
from sqlalchemy import create_engine,text


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--harness',action='append',choices=['technical','fundamental','valuation','research','filing','screening','sentiment','portfolio','public'])
    parser.add_argument('--public-demo',action='store_true');parser.add_argument('--http-only',action='store_true');args=parser.parse_args()
    if not os.getenv('TEST_DATABASE_URL','').startswith('postgresql'):parser.error('Disposable TEST_DATABASE_URL required')
    base=create_engine(os.environ['TEST_DATABASE_URL']);schema='browser_filing_'+uuid4().hex;engine=None;process=None
    with base.begin() as connection:connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    try:
        url=base.url.update_query_dict({'options':'-csearch_path='+schema});engine=create_engine(url)
        from backend.migrations import upgrade
        from backend.financial_demo import seed as seed_financial
        from backend.universe import seed
        from scripts.fetch_data import upsert_to_postgres,add_indicators
        import pandas as pd
        upgrade(engine)
        if args.public_demo:
            from backend.public_demo import seed as public_seed
            public_seed(engine)
        else:
            seed(engine);seed_financial(engine)
        from backend.sentiment.demo import seed as seed_sentiment
        if not args.public_demo:seed_sentiment(engine)
        for path in (() if args.public_demo else ('data/processed/stocks_processed.csv','data/processed/benchmarks_demo.csv')):
            frame=pd.read_csv(path);frame['Date']=pd.to_datetime(frame['Date'])
            upsert_to_postgres(add_indicators(frame) if 'benchmark' in path else frame,target_engine=engine)
        with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        key=secrets.token_urlsafe(24);portfolio_key=secrets.token_urlsafe(24)
        env={**os.environ,'DATABASE_URL':url.render_as_string(hide_password=False),'DEPLOYMENT_MODE':'public_demo' if args.public_demo else 'local',
            'RESEARCH_API_KEY':'' if args.public_demo else key,'PORTFOLIO_API_KEY':'' if args.public_demo else portfolio_key,'PORTFOLIO_LLM_ENABLED':'false','RESEARCH_CHECKPOINTS_ENABLED':'false'}
        with tempfile.TemporaryFile() as log:
            process=subprocess.Popen([sys.executable,'-m','uvicorn','backend.main:app','--host','127.0.0.1','--port',str(port)],env=env,stdout=log,stderr=log)
            address=f'http://127.0.0.1:{port}';deadline=time.monotonic()+90
            while time.monotonic()<deadline:
                try:
                    with urlopen(address+'/health',timeout=1):break
                except OSError:
                    if process.poll() is not None:raise RuntimeError('Isolated API failed to start')
                    time.sleep(.25)
            else:raise RuntimeError('Isolated API startup deadline reached')
            try:
                if args.http_only:
                    subprocess.run([sys.executable,'-m','scripts.smoke_test','--base-url',address],env=env,check=True,timeout=90)
                for harness in ([] if args.http_only else args.harness or ['technical','fundamental','valuation','research','filing','screening','sentiment','portfolio']):
                    print('Running browser:', harness, flush=True)
                    subprocess.run(['node','scripts/check_'+harness+'_dashboard.cjs'],env={**env,'TEST_BASE_URL':address,'TEST_RESEARCH_KEY':key,'TEST_PORTFOLIO_KEY':portfolio_key},check=True,timeout=210 if harness=="public" else 120)
                print('All requested isolated offline browser harnesses passed')
            except Exception:
                print('Isolated browser failed. See the harness diagnostics above.', flush=True)
                raise
    finally:
        if process:
            process.terminate()
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:process.kill();process.wait()
        if engine:engine.dispose()
        with base.begin() as connection:connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        base.dispose()


if __name__=='__main__':main()
