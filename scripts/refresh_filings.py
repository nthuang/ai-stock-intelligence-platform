"""Bounded explicit SEC primary document refresh. Read APIs never invoke this."""
import argparse
import json
import os


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ticker', required=True)
    parser.add_argument('--form', action='append', choices=['10-K','10-Q','10-K/A','10-Q/A'])
    parser.add_argument('--limit', type=int, default=4)
    parser.add_argument('--schema', default=os.getenv('FILING_CORPUS_SCHEMA','sec_corpus'))
    parser.add_argument('--model-directory', default=os.getenv('FILING_MODEL_DIRECTORY'))
    parser.add_argument('--database-url-env', required=True)
    parser.add_argument('--approve-sec-requests', action='store_true')
    args = parser.parse_args()
    if not args.model_directory:
        parser.error('--model-directory or FILING_MODEL_DIRECTORY required')
    if not args.approve_sec_requests:
        parser.error('Live SEC requests require --approve-sec-requests after operator approval')
    if not os.environ.get(args.database_url_env):
        parser.error('Selected database URL environment variable is unset')
    from sqlalchemy import create_engine
    from backend.filings.parsing import PinnedTokenizer
    from backend.filings.ingestion import refresh_filings
    tokenizer = PinnedTokenizer(args.model_directory)
    engine = create_engine(os.environ[args.database_url_env])
    try:
        result = refresh_filings(engine,args.ticker.upper(),tokenizer,approved=True,
            forms=args.form or ('10-K','10-Q','10-K/A','10-Q/A'),limit=args.limit,schema=args.schema)
        print(json.dumps(result))
        if result['status'] != 'ok':
            raise SystemExit(1)
    finally:
        engine.dispose()


if __name__ == '__main__':
    main()
