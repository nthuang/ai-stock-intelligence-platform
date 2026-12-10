"""Frozen expanded synthetic retrieval benchmark; never fabricates human approval."""
import argparse
from datetime import datetime,timezone
from hashlib import sha256
import html
import json
import math
import os
from pathlib import Path
import statistics
from uuid import uuid4
from sqlalchemy import create_engine,select,text
from scripts.evaluate_filings import metrics


def review_status(dataset,review,identity):
    expected={q['id']+'|'+d['id']+'/'+section for q in dataset['queries'] for d in dataset['documents']
        if d['ticker'] in (q['ticker'],'DEMOL') for section in d['sections']}
    judgments=review.get('judgments',[])
    ids=[row.get('id') for row in judgments]
    valid=review.get('dataset_sha256')==identity and len(ids)==len(set(ids)) and set(ids)==expected
    complete=valid and all(row.get('human_review_status') in ('approved','corrected','rejected')
        and row.get('human_approved_relevance_grade') in (0,1,2) and type(row.get('human_approved_relevance_grade')) is int
        and bool(row.get('reviewer','').strip()) for row in judgments)
    return {'worksheet_valid':valid,'independent_review_complete':bool(complete),'judgments':len(judgments)}


def evaluate(engine,dataset,model,review,identity):
    from backend.migrations import upgrade
    from backend.models import FinancialCompany,FinancialFiling
    from backend.financial_data import digest
    from backend.financial_ingestion import upsert
    from backend.filings import storage,indexing,retrieval
    from backend.filings.ingestion import primary_url
    from backend.filings.parsing import PinnedTokenizer
    upgrade(engine);storage.setup(engine);indexing.setup(engine)
    tokenizer=PinnedTokenizer(model.directory);chunks_by_label={};labels_by_chunk={}
    for number,doc in enumerate(dataset['documents'],1):
        cik={'DEMO':'9999999991','DEMOL':'9999999992','EDUCO':'9999999993'}[doc['ticker']]
        accepted=datetime.fromisoformat(doc['accepted_at'].replace('Z','+00:00'));accession=f'{cik}-26-{number:06d}'
        company=dict(ticker=doc['ticker'],cik=cik,name=doc['ticker']+' SYNTHETIC evaluation issuer',provider='synthetic_fixture',retrieved_at=accepted,synthetic=True,sic=None)
        filing=dict(id=digest([doc['ticker'],accession]),ticker=doc['ticker'],accession=accession,form=doc['form'],filed=accepted.date(),
            accepted_at=accepted,report_date=datetime.fromisoformat(doc['report_date']).date(),source_url='https://example.invalid/synthetic',retrieved_at=accepted)
        raw=''.join('<h2>'+html.escape(heading)+'</h2><p>'+html.escape(body)+'</p>' for heading,body in doc['sections'].items()).encode()
        with engine.begin() as connection:
            upsert(connection,FinancialCompany.__table__,[company],['ticker'],update=False)
            connection.execute(FinancialFiling.__table__.insert().values(**filing))
            docid,count=storage.store_document(connection,filing,company,raw,tokenizer,retrieved_at=accepted,source_url=primary_url(cik,accession,'fixture.htm'))
            tables=storage.tables(connection);c=tables['sec_document_chunks'];s=tables['sec_document_sections']
            for row in connection.execute(select(c,s.c.heading).join(s,c.c.section_id==s.c.id).where(c.c.document_id==docid)).mappings():
                label=doc['id']+'/'+row['heading'];chunks_by_label.setdefault(label,[]).append(row['id']);labels_by_chunk[row['id']]=label
    indexed=indexing.index_corpus(engine,model);assert indexed['status']=='ok'
    status=review_status(dataset,review,identity);judgments={row['id']:row for row in review['judgments']};reports={}
    for strategy in ('keyword','semantic','hybrid'):
        results=[]
        for query in dataset['queries']:
            cutoff=datetime.fromisoformat(query['cutoff'].replace('Z','+00:00'))
            grades=dict(query['relevance'])
            if status['independent_review_complete']:
                grades={label:judgments[query['id']+'|'+label]['human_approved_relevance_grade'] for label in chunks_by_label
                    if query['id']+'|'+label in judgments}
            relevant=[chunk for label,grade in grades.items() if grade>0 for chunk in chunks_by_label[label]]
            spec={'query':query['query'],'companies':[query['ticker']],'strategy':strategy,'top_k':10,
                'preserve_filings':query['id']=='longitudinal'}
            if query.get('section'):spec['sections']=[query['section']]
            response=retrieval.search(engine,spec,authorized_companies=[query['ticker']],cutoff=cutoff,
                corpus_version=indexed['corpus_version'],embedder=model)
            ids=[p['id'] for p in response['passages']]
            row={'id':query['id'],'split':query['split'],'retrieved_labels':[labels_by_chunk[i] for i in ids],
                'elapsed_ms':response['diagnostics']['elapsed_ms'],'embedding_ms':response['diagnostics']['embedding_ms'],
                'company_violations':sum(p['ticker']!=query['ticker'] for p in response['passages']),
                'cutoff_violations':sum(datetime.fromisoformat(p['accepted_at'])>cutoff for p in response['passages']),
                'excerpt_failures':sum(sha256(p['original_text'].encode()).hexdigest()!=p['content_hash'] for p in response['passages']),
                'duplicate_rate':(len(ids)-len(set(ids)))/max(1,len(ids)),
                'metrics':{str(k):metrics(ids,relevant,k) for k in (1,3,5,10)},'empty_expected':not relevant,'empty_observed':not ids}
            # Graded nDCG uses the actual proposed/reviewed 0/1/2 judgments.
            gain=[grades.get(labels_by_chunk[i],0) for i in ids]
            ideal=sorted([g for label,g in grades.items() for _ in chunks_by_label.get(label,[]) if g>0],reverse=True)[:10]
            dcg=sum((2**g-1)/math.log2(i+2) for i,g in enumerate(gain));idcg=sum((2**g-1)/math.log2(i+2) for i,g in enumerate(ideal))
            row['graded_ndcg@10']=dcg/idcg if idcg else float(not ids)
            results.append(row)
        summary={}
        for split in ('development','held_out'):
            selected=[r for r in results if r['split']==split];ranked=[r for r in selected if not r['empty_expected']]
            times=sorted(r['elapsed_ms'] for r in selected)
            summary[split]={**{f'recall@{k}':statistics.mean(r['metrics'][str(k)]['recall'] for r in ranked) for k in (1,3,5,10)},
                'precision@5':statistics.mean(r['metrics']['5']['precision'] for r in ranked),'mrr':statistics.mean(r['metrics']['10']['reciprocal_rank'] for r in ranked),
                'ndcg@10':statistics.mean(r['graded_ndcg@10'] for r in ranked),'latency_mean_ms':statistics.mean(times),
                'latency_p95_ms':times[math.ceil(.95*len(times))-1],'embedding_mean_ms':statistics.mean(r['embedding_ms'] for r in selected),
                **{key:sum(r[key] for r in selected) for key in ('company_violations','cutoff_violations','excerpt_failures')},
                'duplicate_rate':statistics.mean(r['duplicate_rate'] for r in selected),
                'empty_checks_passed':all(r['empty_observed'] for r in selected if r['empty_expected'])}
        reports[strategy]={'summary':summary,'per_query':results,'failures':[r['id'] for r in results if r['metrics']['5']['recall']<1]}
    accepted=status['independent_review_complete'] and all(
        summary['recall@5']>=dataset['gates']['recall@5'] and summary['mrr']>=dataset['gates']['mrr']
        and not any(summary[k] for k in ('company_violations','cutoff_violations','excerpt_failures'))
        for result in reports.values() for summary in [result['summary']['held_out']])
    return {'dataset_version':dataset['version'],'dataset_sha256':identity,'human_review':status,'release_accepted':accepted,
        'labels_used':'independently reviewed' if status['independent_review_complete'] else 'proposed agent judgments, NOT human reviewed',
        'corpus_version':indexed['corpus_version'],'model_version':model.version,'gates':dataset['gates'],
        'configuration':{'candidate_pool':40,'top_k':10,'rrf_k':60,'comparison_preserves_filings':True},'results':reports}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--model-directory',required=True)
    parser.add_argument('--output',required=True);parser.add_argument('--check',action='store_true');args=parser.parse_args()
    if not os.getenv('TEST_DATABASE_URL','').startswith('postgresql'):parser.error('Disposable TEST_DATABASE_URL required')
    encoded=Path('data/evaluation/filings-v2.json').read_bytes();identity=sha256(encoded).hexdigest()
    if identity!=Path('data/evaluation/filings-v2.sha256').read_text().strip():raise SystemExit('Frozen dataset hash differs')
    dataset=json.loads(encoded);review=json.loads(Path('data/evaluation/filings-v2-review.json').read_text())
    from backend.filings.embeddings import LocalEmbedder
    model=LocalEmbedder(args.model_directory);model.directory=args.model_directory
    base=create_engine(os.environ['TEST_DATABASE_URL'],isolation_level='AUTOCOMMIT');name='rag_eval_'+uuid4().hex;engine=None;created=False
    try:
        with base.connect() as connection:connection.execute(text(f'CREATE DATABASE "{name}" TEMPLATE template0 ENCODING \'UTF8\''));created=True
        engine=create_engine(base.url.set(database=name).update_query_dict({'options':'-csearch_path=public'}))
        report=evaluate(engine,dataset,model,review,identity);Path(args.output).write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps({name:value['summary'] for name,value in report['results'].items()},indent=2));print('Release accepted:',report['release_accepted'])
        if any(summary[key] for result in report['results'].values() for summary in result['summary'].values()
            for key in ('company_violations','cutoff_violations','excerpt_failures')):
            raise SystemExit('Hard retrieval security/integrity gate failed')
        if args.check and not report['release_accepted']:raise SystemExit('Release gate unsatisfied; inspect actual human review and ranking/security results')
    finally:
        if engine:engine.dispose()
        if created:
            with base.connect() as connection:connection.execute(text(f'DROP DATABASE "{name}"'))
        base.dispose()


if __name__=='__main__':main()
