"""Provisional synthetic retrieval evaluation on disposable PostgreSQL/pgvector.

No SEC/LLM calls or implicit downloads. Agent-authored labels are NOT a human
relevance benchmark. --check refuses release acceptance until labels are reviewed.
"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import html
import json
import math
import os
from pathlib import Path
import statistics
from uuid import uuid4
from sqlalchemy import create_engine, select, text


def metrics(predicted, relevant, k):
    selected = predicted[:k]
    relevant = set(relevant)
    seen = set()
    hits = []
    for identifier in selected:
        hits.append(1 if identifier in relevant and identifier not in seen else 0)
        seen.add(identifier)
    dcg = sum(gain/math.log2(rank+2) for rank,gain in enumerate(hits))
    ideal = sum(1/math.log2(rank+2) for rank in range(min(k,len(relevant))))
    return {'recall':sum(hits)/len(relevant) if relevant else 1.0,
        'precision':sum(hits)/k,'ndcg':dcg/ideal if ideal else 1.0,
        'reciprocal_rank':next((1/(rank+1) for rank,gain in enumerate(hits) if gain),0.0)}


def evaluate(engine, dataset, model):
    from backend.migrations import upgrade
    from backend.models import FinancialCompany, FinancialFiling
    from backend.financial_data import digest
    from backend.filings import storage, indexing, retrieval
    from backend.filings.ingestion import primary_url
    from backend.filings.parsing import PinnedTokenizer
    upgrade(engine)
    storage.setup(engine)
    indexing.setup(engine)
    accepted = datetime(2025,3,1,15,tzinfo=timezone.utc)
    cutoff = datetime(2026,1,1,tzinfo=timezone.utc)
    tokenizer = PinnedTokenizer(model.directory)
    queries = []
    for number,(ticker,issuer) in enumerate(dataset['issuers'].items(),1):
        accession = issuer['cik']+'-25-000001'
        company = dict(ticker=ticker,cik=issuer['cik'],name=issuer['name'],sic=None,provider='synthetic_fixture',
            retrieved_at=cutoff,synthetic=True)
        filing = dict(id=digest([ticker,accession]),ticker=ticker,accession=accession,form='10-K',
            filed=accepted.date(),accepted_at=accepted,report_date=datetime(2024,12,31).date(),
            source_url='https://example.invalid/synthetic-fixture',retrieved_at=cutoff)
        content = ''.join('<h2>'+html.escape(topic['heading'])+'</h2><p>'+html.escape(topic['text'].format(**issuer))+'</p>'
            for topic in dataset['topics']).encode()
        with engine.begin() as connection:
            connection.execute(FinancialCompany.__table__.insert().values(**company))
            connection.execute(FinancialFiling.__table__.insert().values(**filing))
            document_id,count = storage.store_document(connection,filing,company,content,tokenizer,
                retrieved_at=cutoff,source_url=primary_url(issuer['cik'],accession,'synthetic.htm'))
            expected = storage.tables(connection)
            chunks = connection.execute(select(expected['sec_document_chunks']).where(
                expected['sec_document_chunks'].c.document_id==document_id)).mappings().all()
        for topic in dataset['topics']:
            passage = topic['text'].format(**issuer)
            relevant = [chunk['id'] for chunk in chunks if passage in chunk['original_text']]
            assert relevant, 'Every authored relevance judgment must map to an exact source passage'
            queries.append({'id':ticker+':'+topic['id'],'ticker':ticker,'query':topic['query'],
                'split':dataset['split'][ticker],'relevant':relevant})
    indexed = indexing.index_corpus(engine,model)
    assert indexed['status']=='ok'
    output = {}
    for strategy in ('keyword','semantic','hybrid'):
        results = []
        for query in queries:
            result = retrieval.search(engine,{'query':query['query'],'companies':[query['ticker']],
                'strategy':strategy,'top_k':10},authorized_companies=[query['ticker']],cutoff=cutoff,
                corpus_version=indexed['corpus_version'],embedder=model)
            ids = [passage['id'] for passage in result['passages']]
            results.append({'id':query['id'],'split':query['split'],'status':result['status'],
                'relevant':query['relevant'],'retrieved':ids,
                'company_violations':sum(p['ticker']!=query['ticker'] for p in result['passages']),
                'cutoff_violations':sum(datetime.fromisoformat(p['accepted_at'])>cutoff for p in result['passages']),
                'exact_excerpt_failures':sum(sha256(p['original_text'].encode()).hexdigest()!=p['content_hash'] for p in result['passages']),
                'duplicate_ids':len(ids)-len(set(ids)), 'elapsed_ms':result['diagnostics']['elapsed_ms'],
                'embedding_ms':result['diagnostics']['embedding_ms'],
                'metrics':{str(k):metrics(ids,query['relevant'],k) for k in (1,3,5,10)}})
        summaries = {}
        for split in ('tuning','evaluation'):
            selected = [row for row in results if row['split']==split]
            latency = sorted(row['elapsed_ms'] for row in selected)
            summaries[split] = {'queries':len(selected),
                **{'recall@'+str(k):statistics.mean(row['metrics'][str(k)]['recall'] for row in selected) for k in (1,3,5,10)},
                'mrr':statistics.mean(row['metrics']['10']['reciprocal_rank'] for row in selected),
                'ndcg@10':statistics.mean(row['metrics']['10']['ndcg'] for row in selected),
                'precision@5':statistics.mean(row['metrics']['5']['precision'] for row in selected),
                'latency_mean_ms':statistics.mean(latency),'latency_p95_ms':latency[math.ceil(.95*len(latency))-1],
                'embedding_mean_ms':statistics.mean(row['embedding_ms'] for row in selected),
                'company_violations':sum(row['company_violations'] for row in selected),
                'cutoff_violations':sum(row['cutoff_violations'] for row in selected),
                'exact_excerpt_failures':sum(row['exact_excerpt_failures'] for row in selected),
                'duplicate_result_rate':sum(row['duplicate_ids'] for row in selected)/max(1,sum(len(row['retrieved']) for row in selected))}
        # No accepted filings at this earlier cutoff: both branches must return empty.
        empty = retrieval.search(engine,{'query':'liquidity','companies':['DEMO'],'strategy':strategy},
            authorized_companies=['DEMO'],cutoff=datetime(2024,1,1,tzinfo=timezone.utc),
            corpus_version=indexed['corpus_version'],embedder=model)
        assert empty['status']=='empty' and not empty['passages']
        output[strategy] = {'summary':summaries,'per_query':results,
            'empty_historical_scope_passed':True,'failures':[row['id'] for row in results if row['metrics']['10']['recall']<1]}
    return {'dataset_version':dataset['version'],'judgment_status':dataset['judgment_status'],
        'release_accepted':False,'limitations':dataset['limitations'],
        'corpus_version':indexed['corpus_version'],'model_version':model.version,
        'configuration':{'chunk_tokens':384,'overlap':48,'candidate_pool':40,'top_k':10,'rrf_k':60,
            'retrieval_version':indexing.RETRIEVAL_VERSION,'cosine':'exact','lexical':'PostgreSQL English FTS'},
        'results':output}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model-directory',required=True)
    parser.add_argument('--dataset',default='tests/fixtures/filing_retrieval_v1.json')
    parser.add_argument('--output',required=True)
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    if not os.environ.get('TEST_DATABASE_URL','').startswith('postgresql'):
        parser.error('Set TEST_DATABASE_URL to a disposable PostgreSQL cluster')
    from backend.filings.embeddings import LocalEmbedder
    model = LocalEmbedder(args.model_directory)
    model.directory = args.model_directory
    dataset = json.loads(Path(args.dataset).read_text(encoding='utf-8'))
    base = create_engine(os.environ['TEST_DATABASE_URL'],isolation_level='AUTOCOMMIT')
    name = 'rag_eval_'+uuid4().hex
    engine = None
    created = False
    try:
        with base.connect() as connection:
            connection.execute(text(f'CREATE DATABASE "{name}" TEMPLATE template0 ENCODING \'UTF8\''))
            created = True
        engine = create_engine(base.url.set(database=name).update_query_dict({'options':'-csearch_path=public'}))
        report = evaluate(engine,dataset,model)
        Path(args.output).write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps({strategy:result['summary'] for strategy,result in report['results'].items()},indent=2))
        print('Provisional synthetic baseline only; independent human relevance review required.')
        hard_fail = any(summary[key] for result in report['results'].values() for summary in result['summary'].values()
            for key in ('company_violations','cutoff_violations','exact_excerpt_failures'))
        if hard_fail or args.check:
            raise SystemExit('Retrieval release gate not accepted; inspect report and human-review requirement')
    finally:
        if engine:
            engine.dispose()
        if created:
            with base.connect() as connection:
                connection.execute(text(f'DROP DATABASE "{name}"'))
        base.dispose()


if __name__ == '__main__':
    main()
