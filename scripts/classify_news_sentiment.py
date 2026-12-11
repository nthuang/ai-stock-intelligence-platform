"""Explicit bounded local classification of stored news; never retrieves news."""
import argparse,os
os.environ['PYTHON_DOTENV_DISABLED']='1'


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--directory',required=True)
    parser.add_argument('--database-url-env',required=True);parser.add_argument('--ticker',action='append')
    parser.add_argument('--limit',type=int,default=100);args=parser.parse_args()
    if not os.getenv(args.database_url_env):parser.error('Explicit operator-selected database variable required')
    from sqlalchemy import create_engine
    from backend.migrations import require_current
    from backend.sentiment.inference import LocalSentiment
    from backend.sentiment.service import classify
    engine=create_engine(os.environ[args.database_url_env]);require_current(engine)
    try:print(classify(engine,LocalSentiment(args.directory),limit=args.limit,tickers=args.ticker))
    finally:engine.dispose()


if __name__=='__main__':main()
