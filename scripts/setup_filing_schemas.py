"""Explicit operator invocation only; never run by API startup."""
import argparse
import os
from sqlalchemy import create_engine


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--database-url-env',required=True);args=parser.parse_args()
    if not os.getenv(args.database_url_env):parser.error('Operator-selected database URL variable required')
    from backend.filings import storage,indexing
    engine=create_engine(os.environ[args.database_url_env])
    try:
        storage.setup(engine,os.getenv('FILING_CORPUS_SCHEMA','sec_corpus'))
        indexing.setup(engine,os.getenv('FILING_INDEX_SCHEMA','financial_rag'),os.getenv('FILING_CORPUS_SCHEMA','sec_corpus'))
        print('Explicit filing corpus/index setup verified')
    finally:engine.dispose()


if __name__=='__main__':main()
