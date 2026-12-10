"""Filing snapshot recovery uses only the original immutable evidence membership."""
from uuid import uuid4
import pytest
from sqlalchemy import text,select
from tests.test_filing_retrieval import indexed,FixtureEmbedder
from tests.test_filing_storage import corpus_engine,identities,persist,NOW
from backend.filings import service,indexing
from backend.agents.checkpointing import setup,execute


@pytest.mark.parametrize('remove_snapshot',[False,True])
def test_durable_filing_recovery_pins_corpus_or_fails_bounded(indexed,monkeypatch,remove_snapshot):
    engine,corpus,index,model,original=indexed
    monkeypatch.setenv('DATA_MODE','live');monkeypatch.setenv('FILING_RAG_ENABLED','true')
    monkeypatch.setenv('FILING_CORPUS_SCHEMA',corpus);monkeypatch.setenv('FILING_INDEX_SCHEMA',index)
    monkeypatch.setenv('RESEARCH_LLM_ENABLED','false');monkeypatch.setattr(service,'embedder',lambda _:model)
    schema='filing_graph_'+uuid4().hex
    try:
        setup(engine,schema=schema)
        initial=execute(engine,{'question':'Analyze AAPL business model and supplier risks','companies':['AAPL'],
            'domains':['fundamental'],'cutoff':NOW},schema=schema,interrupt_after=['supervisor'])
        assert initial.lifecycle=='interrupted' and initial.filing_snapshot['corpus_version']==original['corpus_version']
        sections=service.section_catalog(engine,'AAPL',NOW,initial.filing_snapshot,'0000000001-26-000001')
        assert len(sections)==2
        selected=service.rows(engine,['AAPL'],NOW,initial.filing_snapshot,accession='0000000001-26-000001',section=sections[0]['id'])
        assert selected and all(row['section_id']==sections[0]['id'] for row in selected)
        company,filing=identities(engine,'0000000001-26-000002')
        persist(engine,corpus,company,filing,b'<h1>Business</h1><p>New supplier source must not replace saved research.</p>')
        newer=indexing.index_corpus(engine,model,schema=index,corpus_schema=corpus)
        assert newer['corpus_version']!=original['corpus_version']
        if remove_snapshot:
            with engine.begin() as connection:
                tables=indexing.tables(connection,index,corpus)
                connection.execute(tables['corpus_members'].delete().where(tables['corpus_members'].c.corpus_id==original['corpus_version']))
                connection.execute(tables['corpus_versions'].delete().where(tables['corpus_versions'].c.id==original['corpus_version']))
        events=[]
        resumed=execute(engine,thread_id=initial.research_id,resume=True,schema=schema,on_event=events.append)
        assert resumed.filing_snapshot==initial.filing_snapshot and resumed.analysis_cutoff==initial.analysis_cutoff
        assert resumed.usage.llm_calls==0 and resumed.usage.news_calls==0
        if remove_snapshot:
            assert resumed.status=='partial' and any('did not replace' in warning for warning in resumed.warnings)
        else:
            assert any(e.kind=='filing_disclosure' for e in resumed.evidence)
            assert all('New supplier source' not in str(e.value) for e in resumed.evidence)
            assert any(e['event']=='filing_retrieval_completed' for e in events)
            replay=execute(engine,thread_id=initial.research_id,resume=True,schema=schema)
            assert replay.model_dump()==resumed.model_dump()
    finally:
        with engine.begin() as connection:connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))


def test_frozen_review_never_claims_unperformed_human_approval():
    import json
    from hashlib import sha256
    from pathlib import Path
    from scripts.evaluate_filings_v2 import review_status
    raw=Path('data/evaluation/filings-v2.json').read_bytes()
    dataset=json.loads(raw);review=json.loads(Path('data/evaluation/filings-v2-review.json').read_text())
    status=review_status(dataset,review,sha256(raw).hexdigest())
    assert status['worksheet_valid'] and not status['independent_review_complete'] and status['judgments']==287
    assert all(row['human_approved_relevance_grade'] is None for row in review['judgments'])
