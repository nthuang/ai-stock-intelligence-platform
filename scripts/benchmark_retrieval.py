"""Thirty warm repeated retrieval queries; frozen fictional corpus, no tuning."""
import os
os.environ['PYTHON_DOTENV_DISABLED']='1'
import argparse,json,time,platform
from pathlib import Path
from uuid import uuid4
from hashlib import sha256
from datetime import datetime
from sqlalchemy import create_engine,text
import numpy as np


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--model-directory',required=True);parser.add_argument('--output',required=True);args=parser.parse_args()
    if not os.getenv('TEST_DATABASE_URL','').startswith('postgresql'):parser.error('Disposable TEST_DATABASE_URL required')
    from scripts.evaluate_filings_v2 import evaluate
    from backend.filings.embeddings import LocalEmbedder
    from backend.filings.retrieval import search
    root=Path('data/evaluation');encoded=(root/'filings-v2.json').read_bytes();identity=sha256(encoded).hexdigest()
    assert identity==(root/'filings-v2.sha256').read_text().strip()
    dataset=json.loads(encoded);review=json.loads((root/'filings-v2-review.json').read_text())
    base=create_engine(os.environ['TEST_DATABASE_URL'],isolation_level='AUTOCOMMIT');name='retrieval_perf_'+uuid4().hex;engine=None
    with base.connect() as connection:connection.execute(text(f'CREATE DATABASE "{name}" TEMPLATE template0 ENCODING \'UTF8\''))
    try:
        engine=create_engine(base.url.set(database=name));model=LocalEmbedder(args.model_directory);model.directory=args.model_directory
        setup=evaluate(engine,dataset,model,review,identity);results={}
        query=dataset['queries'][0];cutoff=datetime.fromisoformat(query['cutoff'].replace('Z','+00:00'))
        for strategy in ('keyword','semantic','hybrid'):
            timings=[]
            for _ in range(31):
                started=time.perf_counter();response=search(engine,{'query':query['query'],'companies':[query['ticker']],
                    'strategy':strategy,'top_k':10},authorized_companies=[query['ticker']],cutoff=cutoff,
                    corpus_version=setup['corpus_version'],embedder=model)
                timings.append((time.perf_counter()-started)*1000)
                assert response['passages'] and all(p['ticker']==query['ticker'] for p in response['passages'])
            results[strategy]={'first_after_corpus_evaluation_ms':timings[0],'warm_n':30,'median_ms':float(np.median(timings[1:])),
                'p95_ms':float(np.percentile(timings[1:],95)),'errors':0}
        report={'scope':'Repeated fixed business-model query; small six-document frozen fictional corpus; real BGE and PostgreSQL/pgvector; no live data or ranking tune.',
            'query_id':query['id'],'dataset_sha256':identity,'python':platform.python_version(),'corpus_documents':len(dataset['documents']),
            'human_acceptance':setup['human_review'],'results':results}
        Path(args.output).write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
    finally:
        if engine:engine.dispose()
        with base.connect() as connection:connection.execute(text(f'DROP DATABASE "{name}"'))
        base.dispose()


if __name__=='__main__':main()
