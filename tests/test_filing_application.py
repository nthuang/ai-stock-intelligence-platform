from datetime import datetime,timezone
from copy import deepcopy
import pytest
from tests.test_api import client
from tests.test_langgraph_migration import database
from backend.filings import service,demo
from backend.agents.graph import run
from backend.agents.validation import evidence_for,validate_findings
from backend.agents.state import ToolResult,ResearchState,ResearchRequest,Limits,Plan
from backend.agents.tools import ToolRegistry
from backend.agents.budgets import Budget
from backend.agents.cache import key_for

CUTOFF=datetime(2026,6,1,tzinfo=timezone.utc)
HEADERS={'X-Research-Key':'test-notification-key'}


def test_filing_api_auth_search_evidence_and_filters(client):
    assert client.get('/filings/DEMO').status_code==403
    catalog=client.get('/filings/DEMO',headers=HEADERS).json()
    assert catalog['status']=='ok' and len(catalog['filings'])==3
    result=client.post('/filings/search',headers=HEADERS,json={'query':'supplier risks','companies':['DEMO'],'cutoff':CUTOFF.isoformat()}).json()
    assert result['status']=='ok' and result['passages'][0]['synthetic']
    passage=result['passages'][0]
    fetched=client.get('/filings/evidence/'+passage['evidence_id'],headers=HEADERS,params={'ticker':'DEMO','corpus_version':result['snapshot']['corpus_version']}).json()
    assert fetched['passages'][0]['original_text']==passage['original_text'] and passage['source_url'] is None
    wrong=client.post('/filings/search',headers=HEADERS,json={'query':'supplier','companies':['UNKNOWN']})
    assert wrong.status_code==422
    unavailable=client.post('/filings/search',headers=HEADERS,json={'query':'supplier','companies':['DEMO'],'sections':['99']}).json()
    assert unavailable['status']=='empty'
    historical=client.get('/filings/DEMO',headers=HEADERS,params={'cutoff':'2025-06-01T00:00:00Z'}).json()
    assert len(historical['filings'])==1
    assert client.post('/filings/search',headers=HEADERS,json={'query':'supplier','companies':['DEMO'],'top_k':1000}).status_code==422


def test_public_demo_never_exposes_live_filings(client,monkeypatch):
    monkeypatch.setenv('DEPLOYMENT_MODE','public_demo')
    monkeypatch.setattr(service,'embedder',lambda *a:pytest.fail('Implicit model or provider access'))
    for strategy in ('keyword','semantic','hybrid'):
        result=client.post('/filings/search',json={'query':'business sensors','companies':['DEMO'],'strategy':strategy}).json()
        assert result['status']=='ok' and 'fixture' in result['model_version']
    assert client.get('/filings/AAPL').json()['status']=='empty'


def test_aligned_longitudinal_identical_changed_amendment_and_missing(database):
    snapshot=service.pin(database)
    result=service.compare(database,['DEMO'],CUTOFF,snapshot,['DEMO-ANNUAL-1','DEMO-ANNUAL-2'])
    states={row['section']:row['status'] for row in result['alignments']}
    assert states['Business']=='text_identical' and states['Risk Factors']=='text_differs'
    business=[p for p in result['passages'] if p['section_heading']=='Business']
    assert len(business)==2 and business[0]['evidence_id']!=business[1]['evidence_id']
    amended=service.compare(database,['DEMO'],CUTOFF,snapshot,['DEMO-ANNUAL-2','DEMO-ANNUAL-3'],section='Risk Factors')
    assert amended['alignments'][0]['status']=='text_differs'
    absent=service.compare(database,['DEMO'],CUTOFF,snapshot,['DEMO-ANNUAL-1','not-stored'])
    assert absent['status']=='partial' and 'never establishes' in absent['limitation']
    old=service.compare(database,['DEMO'],datetime(2025,6,1,tzinfo=timezone.utc),snapshot,['DEMO-ANNUAL-1','DEMO-ANNUAL-2'])
    assert old['status']=='partial'


def test_fundamental_graph_collects_filings_but_simple_definition_does_not(database):
    report=run(database,{'question':'Analyze DEMO business model and management strategy','companies':['DEMO'],'domains':['fundamental'],'cutoff':CUTOFF})
    assert report.filing_snapshot['corpus_version']==demo.VERSION
    assert any(result.name=='filing_search' for result in report.results)
    assert any(e.kind=='filing_disclosure' for e in report.evidence)
    assert any(f.category=='quotation' for analyst in report.analysts for f in analyst.findings)
    assert report.usage.llm_calls==0 and report.usage.news_calls==0
    direct=run(database,{'question':'What does P/E mean?'})
    assert direct.status=='direct' and not direct.filing_snapshot and not direct.results


def test_filing_claims_require_exact_attributed_evidence(database):
    data=service.search(database,{'query':'supplier','companies':['DEMO']},authorized_companies=['DEMO'],cutoff=CUTOFF,snapshot=service.pin(database))
    eligible=evidence_for([ToolResult(name='filing_search',domain='fundamental',status='ok',data={'DEMO':data})])
    e=eligible[0]
    valid={'evidence_id':e.id,'company':'DEMO','interpretation':'filing_quote','evidence_quote':e.value}
    assert validate_findings([valid],eligible,'fundamental','groq')[0][0].category=='quotation'
    for changed in ({'company':'AAPL'},{'interpretation':'guaranteed_competitive_advantage'},
        {'evidence_quote':'Management guarantees 100 percent revenue growth.'},{'text':'Invented claim'},{'interpretation':'profitable'}):
        accepted,rejected=validate_findings([{**valid,**changed}],eligible,'fundamental','groq')
        assert not accepted and rejected


def test_scoped_tools_duplicate_budget_and_cache_identity(database):
    report=ResearchState(request=ResearchRequest(question='DEMO business model',companies=['DEMO']),plan=Plan(route='workflow',objective='business',reason='fixture',companies=['DEMO'],domains=['fundamental']),
        analysis_cutoff=CUTOFF,limits=Limits(),filing_snapshot=service.pin(database))
    budget=Budget(report.limits);registry=ToolRegistry(database,report,budget)
    call={'name':'filing_search','companies':['DEMO'],'query':'supplier'}
    assert registry.execute('fundamental',call).status=='ok'
    used=budget.usage.tool_calls
    assert registry.execute('fundamental',call).cached and budget.usage.tool_calls==used
    with pytest.raises(ValueError):registry.execute('technical',call)
    with pytest.raises(ValueError):registry.execute('fundamental',{**call,'companies':['AAPL']})
    before=key_for(report);changed=report.model_copy(deep=True);changed.filing_snapshot['corpus_version']='new'
    assert key_for(changed)!=before


def test_disabled_rag_does_not_initialize_schema_or_load_model(database,monkeypatch):
    monkeypatch.setenv('DATA_MODE','live');monkeypatch.setenv('FILING_RAG_ENABLED','false')
    monkeypatch.setattr(service.indexing,'verify',lambda *a:pytest.fail('Implicit schema setup/read'))
    assert service.pin(database)['status']=='disabled'


def test_comparison_fusion_retains_identical_filing_provenance():
    from backend.filings.retrieval import fuse
    originals=[row for row in demo.passages() if row['section_heading']=='Business'][:2]
    branches={'keyword':[{**row,'score':1.0} for row in originals]}
    assert len(fuse(branches,top_k=5)[0])==1
    assert len(fuse(branches,top_k=5,preserve_filings=True)[0])==2


def test_local_retrieval_capacity_is_bounded(database):
    assert service._retrieval_slots.acquire(blocking=False)
    assert service._retrieval_slots.acquire(blocking=False)
    try:
        result=service.search(database,{'query':'supplier','companies':['DEMO']},authorized_companies=['DEMO'],
            cutoff=CUTOFF,snapshot=service.pin(database))
        assert result['status']=='unavailable' and 'capacity' in result['reason']
    finally:
        service._retrieval_slots.release();service._retrieval_slots.release()
