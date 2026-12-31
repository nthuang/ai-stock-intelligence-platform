"""All PostgreSQL writes target random test-created schemas in TEST_DATABASE_URL."""
import base64
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import os
from uuid import uuid4
import pytest
from sqlalchemy import create_engine, select, text, func
from backend.filings import storage, ingestion
from backend.financial_data import digest
from backend.models import FinancialCompany, FinancialFiling
from tests.test_filing_parsing import FixtureTokenizer

NOW = datetime(2026, 1, 5, tzinfo=timezone.utc)
RAW = b'<h1>Item 1. Business</h1><p>SYNTHETIC fixture: DEMO makes industrial sensors.</p><h1>Item 1A. Risk Factors</h1><p>One supplier supplies components.</p>'


@pytest.fixture
def corpus_engine():
    url = os.getenv('TEST_DATABASE_URL','')
    if not url.startswith('postgresql'):
        pytest.skip('Set TEST_DATABASE_URL to a disposable PostgreSQL database')
    base = create_engine(url)
    app_schema = 'filing_app_' + uuid4().hex
    corpus_schema = 'filing_corpus_' + uuid4().hex
    with base.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{app_schema}"'))
    engine = create_engine(base.url.update_query_dict({'options':'-csearch_path='+app_schema}))
    try:
        from backend.migrations import upgrade
        upgrade(engine)
        storage.setup(engine, corpus_schema)
        yield engine, corpus_schema
    finally:
        engine.dispose()
        with base.begin() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{corpus_schema}" CASCADE'))
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{app_schema}" CASCADE'))
        base.dispose()


def identities(engine, accession='0000000001-26-000001', form='10-K', accepted_at=NOW-timedelta(days=2)):
    company = dict(ticker='AAPL', cik='0000000001', name='Synthetic test identity, not an actual disclosure', sic=None,
        provider='sec',retrieved_at=NOW,synthetic=False)
    filing = dict(id=digest(['AAPL',accession]),ticker='AAPL',accession=accession,form=form,
        filed=(NOW-timedelta(days=2)).date(),accepted_at=accepted_at,report_date=(NOW-timedelta(days=5)).date(),
        source_url='https://www.sec.gov/Archives/edgar/data/1/'+accession.replace('-','')+'/'+accession+'-index.html',retrieved_at=NOW)
    from backend.financial_ingestion import upsert
    with engine.begin() as connection:
        upsert(connection,FinancialCompany.__table__,[company],['ticker'],update=False)
        upsert(connection,FinancialFiling.__table__,[filing],['id'],update=False)
    return company, filing


def persist(engine, schema, company, filing, raw=RAW):
    with engine.begin() as connection:
        return storage.store_document(connection,filing,company,raw,FixtureTokenizer(),retrieved_at=NOW,
            source_url=ingestion.primary_url(company['cik'],filing['accession'],'demo.htm'),schema=schema)


def test_corpus_setup_idempotent_preserves_app_schema(corpus_engine):
    engine, schema = corpus_engine
    from backend.migrations import require_current
    assert storage.setup(engine,schema) == 1
    require_current(engine)
    with engine.connect() as connection:
        assert storage.verify(connection,schema)
        assert len(storage.corpus_version(connection,schema)) == 64


def test_immutable_documents_exact_spans_duplicates_and_versions(corpus_engine):
    engine, schema = corpus_engine
    company, filing = identities(engine)
    first, count = persist(engine,schema,company,filing)
    assert persist(engine,schema,company,filing) == (first,count)
    with engine.connect() as connection:
        expected = storage.tables(connection,schema)
        old_version = storage.corpus_version(connection,schema)
        docs, chunk_table = expected['sec_documents'],expected['sec_document_chunks']
        row = connection.execute(select(docs)).mappings().one()
        assert bytes(row['raw_html']) == RAW and row['raw_hash'] == sha256(RAW).hexdigest()
        for chunk in connection.execute(select(chunk_table)).mappings():
            assert row['source_text'][chunk['start_offset']:chunk['end_offset']] == chunk['original_text']
            assert sha256(chunk['original_text'].encode()).hexdigest() == chunk['content_hash']
    second, _ = persist(engine,schema,company,filing,RAW.replace(b'One supplier',b'Two suppliers'))
    assert first != second
    with engine.connect() as connection:
        assert connection.scalar(select(func.count()).select_from(storage.tables(connection,schema)['sec_documents'])) == 2
        assert old_version != storage.corpus_version(connection,schema)


def test_unknown_schema_and_drift_refused(corpus_engine):
    engine, schema = corpus_engine
    with engine.begin() as connection:
        connection.execute(text(f'ALTER TABLE "{schema}".sec_documents ADD COLUMN unexpected integer'))
    with pytest.raises(RuntimeError,match='columns'):
        storage.setup(engine,schema)


def test_scope_url_and_acceptance_validation(corpus_engine):
    engine, schema = corpus_engine
    company, filing = identities(engine)
    for changed in ({**company,'ticker':'MSFT'},{**company,'cik':'0000000002'}):
        with pytest.raises(ValueError):
            with engine.begin() as connection:
                storage.store_document(connection,filing,changed,RAW,FixtureTokenizer(),retrieved_at=NOW,
                    source_url=ingestion.primary_url(company['cik'],filing['accession'],'demo.htm'),schema=schema)
    with pytest.raises(ValueError,match='Aware'):
        persist(engine,schema,company,{**filing,'accepted_at':datetime(2026,1,1)})


def submissions():
    return {'cik':1,'name':'SYNTHETIC issuer metadata','filings':{'recent':{
        'accessionNumber':['0000000001-26-000001','0000000001-26-000002'],
        'form':['10-K','10-K/A'],'filingDate':['2026-01-02','2026-01-03'],
        'acceptanceDateTime':['2026-01-02T15:00:00Z','2026-01-03T15:00:00Z'],
        'reportDate':['2025-12-31','2025-12-31'],'primaryDocument':['demo.htm','demo-a.htm']}}}


def fake_fetch(calls, fail_document=False):
    def fetch(url, headers):
        calls.append(url)
        assert 'fixture@example.invalid' in headers['User-Agent']
        if 'company_tickers' in url:
            return {'0':{'ticker':'AAPL','cik_str':1}}
        if 'submissions' in url:
            return submissions()
        if fail_document:
            return {'raw_base64':base64.b64encode(RAW).decode(),'sha256':'0'*64}
        raw = RAW if 'demo-a' not in url else RAW.replace(b'One supplier',b'A revised supplier')
        return {'raw_base64':base64.b64encode(raw).decode(),'sha256':sha256(raw).hexdigest()}
    return fetch


def test_ingestion_approval_identity_incremental_budget_and_amendment(corpus_engine,monkeypatch):
    engine, schema = corpus_engine
    calls = []
    monkeypatch.setenv('DATA_MODE','live')
    monkeypatch.setenv('DEPLOYMENT_MODE','local')
    monkeypatch.delenv('SEC_USER_AGENT',raising=False)
    kwargs = dict(schema=schema,now=NOW,fetch=fake_fetch(calls),sleep=lambda _:None)
    assert ingestion.refresh_filings(engine,'AAPL',FixtureTokenizer(),**kwargs)['status'] == 'approval_required'
    assert ingestion.refresh_filings(engine,'AAPL',FixtureTokenizer(),approved=True,**kwargs)['status'] == 'configuration_required'
    assert calls == []
    monkeypatch.setenv('SEC_USER_AGENT','Filing fixture fixture@example.invalid')
    result = ingestion.refresh_filings(engine,'AAPL',FixtureTokenizer(),approved=True,**kwargs)
    assert result['status'] == 'ok' and len(result['filings']) == 2
    assert all(row['status'] == 'indexed' for row in result['filings'])
    assert len(calls) == 4  # mapping, submissions, two immutable documents
    result = ingestion.refresh_filings(engine,'AAPL',FixtureTokenizer(),approved=True,**kwargs)
    assert all(row['status'] == 'unchanged' for row in result['filings'])
    assert len(calls) == 4
    with engine.connect() as connection:
        documents = storage.tables(connection,schema)['sec_documents']
        rows = connection.execute(select(documents).order_by(documents.c.accession)).mappings().all()
        assert rows[1]['amends_filing_id'] == rows[0]['filing_id']
        from backend.models import FinancialBudget
        assert connection.scalar(select(FinancialBudget.requests).where(FinancialBudget.key == NOW.strftime('sec:%Y-%m-%d'))) == 4


def test_pinned_selection_rejects_changed_primary_url_before_html(corpus_engine,monkeypatch):
    engine, schema = corpus_engine
    monkeypatch.setenv('DATA_MODE','live')
    monkeypatch.setenv('SEC_USER_AGENT','Filing fixture fixture@example.invalid')
    calls = []
    acc = '0000000001-26-000001'
    approved = {acc:('10-K',ingestion.primary_url('0000000001',acc,'other.htm'))}
    result = ingestion.refresh_filings(engine,'AAPL',FixtureTokenizer(),approved=True,schema=schema,
        now=NOW,forms=('10-K',),approved_documents=approved,fetch=fake_fetch(calls),sleep=lambda _:None)
    assert result['status']=='provider_error'
    assert len(calls)==2 and not any('/Archives/' in u for u in calls)


def test_failed_hash_bounded_recovery_preserves_corpus(corpus_engine,monkeypatch):
    engine, schema = corpus_engine
    calls = []
    monkeypatch.setenv('DATA_MODE','live')
    monkeypatch.setenv('DEPLOYMENT_MODE','local')
    monkeypatch.setenv('SEC_USER_AGENT','Filing fixture fixture@example.invalid')
    kwargs = dict(approved=True,schema=schema,fetch=fake_fetch(calls,True),sleep=lambda _:None,forms=('10-K',))
    first = ingestion.refresh_filings(engine,'AAPL',FixtureTokenizer(),now=NOW,**kwargs)
    assert first['status'] == 'partial' and first['filings'][0]['status'] == 'failed'
    assert ingestion.refresh_filings(engine,'AAPL',FixtureTokenizer(),now=NOW+timedelta(minutes=1),**kwargs)['filings'][0]['status'] == 'cooldown'
    for hour in (1,2):
        assert ingestion.refresh_filings(engine,'AAPL',FixtureTokenizer(),now=NOW+timedelta(hours=hour),**kwargs)['status'] == 'partial'
    final = ingestion.refresh_filings(engine,'AAPL',FixtureTokenizer(),now=NOW+timedelta(hours=3),**kwargs)
    assert final['filings'][0]['status'] == 'retry_exhausted'
    with engine.connect() as connection:
        assert connection.scalar(select(func.count()).select_from(storage.tables(connection,schema)['sec_documents'])) == 0


def test_future_and_unknown_acceptance_metadata():
    payload = submissions()
    payload['filings']['recent']['acceptanceDateTime'] = ['', '2027-01-01T00:00:00Z']
    rows = ingestion.candidates('AAPL','0000000001',payload,{'10-K','10-K/A'},4,NOW)
    assert len(rows) == 1 and rows[0][0]['accepted_at'] is None


@pytest.mark.parametrize('filename',['../../secret.htm','https://bad.test/x.htm','a.htm?x=1','a.htm#x','a.pdf','a..htm'])
def test_source_url_rejects_untrusted_paths(filename):
    with pytest.raises(ValueError):
        ingestion.primary_url('0000000001','0000000001-26-000001',filename)


def test_daily_queue_uses_only_pinned_new_accession(corpus_engine,monkeypatch):
    engine,schema=corpus_engine
    monkeypatch.setenv('DATA_MODE','live')
    monkeypatch.setenv('DEPLOYMENT_MODE','local')
    monkeypatch.setenv('SEC_USER_AGENT','Filing fixture fixture@example.invalid')
    calls=[]
    accession='0000000001-26-000002'
    url=ingestion.primary_url('0000000001', accession, 'demo-a.htm')
    kwargs=dict(approved=True,schema=schema,now=NOW,limit=8,queued=True,
                approved_documents={accession:('10-K/A',url)},fetch=fake_fetch(calls),sleep=lambda _:None)
    first=ingestion.refresh_filings(engine,'AAPL',FixtureTokenizer(),**kwargs)
    assert [r['status'] for r in first['filings']]==['indexed']
    assert [u for u in calls if '/Archives/' in u]==[url]
    second=ingestion.refresh_filings(engine,'AAPL',FixtureTokenizer(),**kwargs)
    assert [r['status'] for r in second['filings']]==['unchanged']
    assert [u for u in calls if '/Archives/' in u]==[url]
