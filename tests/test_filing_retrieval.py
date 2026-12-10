import json
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from uuid import uuid4
import pytest
from sqlalchemy import select, text, func
from backend.filings import indexing, retrieval, storage
from tests.test_filing_storage import corpus_engine, identities, persist, NOW


class FixtureEmbedder:
    dimension = 384
    manifest = {'synthetic':True,'method':'fixture-supplier-sensor-onehot-v1','dimension':384}
    version = sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
    def __init__(self):
        self.calls = 0
    def encode(self,texts,*,query=False):
        self.calls += 1
        vectors = []
        for value in texts:
            vector = [0.0]*384
            vector[1 if 'supplier' in value.lower() else 0] = 1.0
            vectors.append(vector)
        return vectors


@pytest.fixture
def indexed(corpus_engine):
    engine, corpus = corpus_engine
    with engine.connect() as connection:
        available = connection.scalar(text("SELECT count(*) FROM pg_available_extension_versions WHERE name='vector' AND version='0.8.2'"))
    if not available:
        pytest.skip('pgvector 0.8.2 binaries required; use disposable PG17 verification environment')
    schema = 'filing_index_'+uuid4().hex
    try:
        indexing.setup(engine,schema,corpus)
        company,filing = identities(engine)
        persist(engine,corpus,company,filing)
        embedder = FixtureEmbedder()
        result = indexing.index_corpus(engine,embedder,schema=schema,corpus_schema=corpus)
        assert result['status'] == 'ok'
        yield engine,corpus,schema,embedder,result
    finally:
        with engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))


def run(indexed,strategy='hybrid',**kwargs):
    engine,corpus,schema,embedder,result = indexed
    spec = {'query':'supplier','companies':['AAPL'],'strategy':strategy,**kwargs}
    return retrieval.search(engine,spec,authorized_companies=['AAPL'],cutoff=NOW,
        corpus_version=result['corpus_version'],embedder=embedder,schema=schema,corpus_schema=corpus)


def test_index_schema_idempotence_and_embedding_reuse(indexed):
    engine,corpus,schema,embedder,first = indexed
    assert first['new_embeddings'] == 2
    calls = embedder.calls
    assert indexing.setup(engine,schema,corpus) == 2
    second = indexing.index_corpus(engine,embedder,schema=schema,corpus_schema=corpus)
    assert second['corpus_version'] == first['corpus_version'] and second['new_embeddings'] == 0
    assert embedder.calls == calls
    with engine.connect() as connection:
        expected = indexing.verify(connection,schema,corpus)
        assert connection.scalar(select(func.count()).select_from(expected['sec_chunk_embeddings'])) == 2
        assert connection.scalar(text(f"SELECT count(*) FROM pg_indexes WHERE schemaname='{schema}' AND indexdef LIKE '%USING gin%'")) == 1


@pytest.mark.parametrize('strategy',['keyword','semantic','hybrid'])
def test_each_branch_exact_fidelity_ranks_and_scope(indexed,strategy):
    result = run(indexed,strategy)
    assert result['status'] == 'ok'
    first = result['passages'][0]
    assert first['ticker'] == 'AAPL' and 'supplier' in first['original_text']
    assert first['evidence_id'] == 'filing:'+first['id']
    assert first['branch_ranks'] and all(value>=1 for value in first['branch_ranks'].values())
    assert first['accepted_at'] <= NOW.isoformat()
    assert 'not probabilities' in result['diagnostics']['score_meaning']
    assert run(indexed,strategy)['passages'] == result['passages']


def test_common_filters_future_company_forms_sections_and_missing_times(indexed):
    engine,corpus,schema,embedder,result = indexed
    # A closer future document, and an unknown-acceptance document, cannot leak.
    for suffix, accepted in [('2',NOW+timedelta(days=1)),('3',None)]:
        company,filing = identities(engine,'0000000001-26-00000'+suffix,accepted_at=accepted)
        persist(engine,corpus,company,filing)
    updated = indexing.index_corpus(engine,embedder,schema=schema,corpus_schema=corpus)
    updated_fixture = engine,corpus,schema,embedder,updated
    for strategy in ('keyword','semantic','hybrid'):
        hits = run(updated_fixture,strategy)['passages']
        assert hits and all(row['accession']=='0000000001-26-000001' for row in hits)
        assert run(updated_fixture,strategy,forms=['10-Q'])['status'] == 'empty'
        assert run(updated_fixture,strategy,sections=['99'])['status'] == 'empty'
        assert run(updated_fixture,strategy,cik='0000000002')['status'] == 'empty'
    with pytest.raises(ValueError,match='authorized'):
        run(updated_fixture,companies=['MSFT'])
    assert run(updated_fixture,sections=['1a'])['passages'][0]['section_item']=='1a'


def test_snapshot_pins_old_source_membership_after_corpus_refresh(indexed):
    engine,corpus,schema,embedder,old = indexed
    old_ids = [row['id'] for row in run(indexed)['passages']]
    company,filing = identities(engine,'0000000001-26-000002',form='10-K/A')
    persist(engine,corpus,company,filing,b'<h1>Item 1A. Risk Factors</h1><p>New supplier disruption disclosure.</p>')
    refreshed = indexing.index_corpus(engine,embedder,schema=schema,corpus_schema=corpus)
    assert refreshed['corpus_version'] != old['corpus_version'] and refreshed['new_embeddings'] == 1
    assert [row['id'] for row in run(indexed)['passages']] == old_ids


def test_missing_model_snapshot_and_empty_lexical_states(indexed):
    engine,corpus,schema,embedder,snapshot = indexed
    kwargs = dict(authorized_companies=['AAPL'],cutoff=NOW,corpus_version=snapshot['corpus_version'],schema=schema,corpus_schema=corpus)
    spec = {'companies':['AAPL'],'query':'supplier'}
    assert retrieval.search(engine,spec,**kwargs)['status']=='unavailable'
    kwargs['corpus_version']='0'*64
    assert retrieval.search(engine,spec,embedder=embedder,**kwargs)['status']=='unavailable'
    assert run(indexed,'keyword',query='zyxqnonexistent')['status']=='empty'


def test_wrong_company_passages_exist_but_never_enter_either_branch(indexed):
    engine,corpus,schema,embedder,old = indexed
    from backend.models import FinancialCompany,FinancialFiling
    from backend.financial_data import digest
    from backend.filings.ingestion import primary_url
    from tests.test_filing_parsing import FixtureTokenizer
    company,filing = identities(engine)
    company = {**company,'ticker':'MSFT','cik':'0000000002','name':'SYNTHETIC wrong-company negative'}
    filing = {**filing,'ticker':'MSFT','id':digest(['MSFT',filing['accession']])}
    with engine.begin() as connection:
        connection.execute(FinancialCompany.__table__.insert().values(**company))
        connection.execute(FinancialFiling.__table__.insert().values(**filing))
        storage.store_document(connection,filing,company,b'<p>supplier supplier supplier: wrong-company hard negative.</p>',
            FixtureTokenizer(),retrieved_at=NOW,source_url=primary_url(company['cik'],filing['accession'],'negative.htm'),schema=corpus)
    current = indexing.index_corpus(engine,embedder,schema=schema,corpus_schema=corpus)
    for strategy in ('keyword','semantic','hybrid'):
        result = run((engine,corpus,schema,embedder,current),strategy)
        assert result['status']=='ok' and all(p['ticker']=='AAPL' for p in result['passages'])


def test_model_metadata_and_historical_cutoff_fail_closed(indexed):
    engine,corpus,schema,embedder,snapshot = indexed
    embedder.manifest = {'different':'methodology'}
    with pytest.raises(ValueError,match='manifest'):
        indexing.index_corpus(engine,embedder,schema=schema,corpus_schema=corpus)
    for cutoff in (datetime(2025,1,1),datetime.now(timezone.utc)+timedelta(days=1)):
        with pytest.raises(ValueError,match='cutoff'):
            retrieval.search(engine,{'companies':['AAPL'],'query':'supplier'},authorized_companies=['AAPL'],
                cutoff=cutoff,corpus_version=snapshot['corpus_version'],schema=schema,corpus_schema=corpus)


def test_corrupted_excerpt_fails_closed(indexed):
    engine,corpus,schema,embedder,snapshot = indexed
    with engine.begin() as connection:
        chunks = storage.tables(connection,corpus)['sec_document_chunks']
        connection.execute(chunks.update().values(original_text='Invented quotation'))
    assert run(indexed)['status']=='unavailable'


def test_failed_embedding_recovers_without_publishing_partial_snapshot(indexed):
    engine,corpus,schema,embedder,snapshot = indexed
    company,filing = identities(engine,'0000000001-26-000002')
    persist(engine,corpus,company,filing,b'<p>Additional fictional supplier source.</p>')
    original = embedder.encode
    embedder.encode = lambda *a,**k: [[0.0]*383]
    with pytest.raises(ValueError,match='384'):
        indexing.index_corpus(engine,embedder,schema=schema,corpus_schema=corpus)
    with engine.connect() as connection:
        corpora = indexing.tables(connection,schema,corpus)['corpus_versions']
        assert connection.scalar(select(func.count()).select_from(corpora).where(corpora.c.complete.is_(False))) == 1
    embedder.encode = original
    repaired = indexing.index_corpus(engine,embedder,schema=schema,corpus_schema=corpus)
    assert repaired['status']=='ok' and repaired['new_embeddings']==1


def test_fusion_dedup_and_stable_ties():
    def row(id,start,end,text='unique',document='d'):
        return dict(id=id,start_offset=start,end_offset=end,normalized_text=text,ticker='AAPL',document_id=document,score=.5)
    first = row('a',0,100,'same')
    duplicate = row('b',10,110,'different')
    other = row('c',0,100,'other',document='e')
    hits,count = retrieval.fuse({'keyword':[first,duplicate,other],'semantic':[other,first,duplicate]},top_k=5)
    assert [item['id'] for item in hits] == ['a','c'] and count==1
    assert hits[0]['branch_ranks']=={'keyword':1,'semantic':2}


@pytest.mark.parametrize('vector',[[0.0]*383,[0.0]*384,[float('nan')]+[0.0]*383,[1.0]*384])
def test_vector_dimension_normalization_and_finiteness(vector):
    with pytest.raises(ValueError):
        indexing.vector_literal(vector)
