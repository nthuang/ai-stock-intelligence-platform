"""No network, secrets or live model during these checks."""
import socket
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import create_engine, select

from backend.agents import checkpointing as cp, provider, supervisor
from backend.agents.analysts import investigate
from backend.agents.budgets import Budget
from backend.agents.state import Limits, ResearchState, ToolResult
from backend.agents.tools import ToolRegistry
from backend.models import NewsUsage
from scripts import groq_pilot as pilot


@pytest.fixture
def engine(tmp_path):
    db = create_engine('sqlite:///'+str(tmp_path/'usage.db'))
    NewsUsage.__table__.create(db)
    yield db
    db.dispose()


def test_natural_routes(monkeypatch):
    monkeypatch.setattr(supervisor.universe,'names',lambda e: {'AAPL':'Apple Inc','MSFT':'Microsoft','NVDA':'NVIDIA Corporation'})
    for i, route in enumerate(pilot.ROUTES):
        req = pilot.question(i)
        assert not req.domains
        assert tuple(supervisor.plan(None,req).domains)==route
    assert supervisor.plan(None,req.model_copy(update={'question':'Analyze XYZ'})).route=='clarification'


def test_budget_survives_restart(engine):
    for kind in ('logical','http'):
        for i, case in enumerate(pilot.CASES):
            for _ in range(case[2]):
                pilot.charge(engine,i,kind)
            with pytest.raises(RuntimeError):
                pilot.charge(engine,i,kind)
        engine.dispose()
        with engine.connect() as c:
            assert c.scalar(select(NewsUsage.searches).where(NewsUsage.period=='gp1:'+kind))==14


@pytest.mark.parametrize('failure',['timeout','redirect','rate','wrong_model','wrong_host','wrong_input'])
def test_failed_requests_never_retry(engine,failure):
    sent=[]
    def dispatch(request):
        sent.append(request.url)
        if failure=='timeout':
            raise httpx.ReadTimeout('ambiguous')
        if failure=='redirect':
            return httpx.Response(307,headers={'Location':pilot.ENDPOINT})
        if failure=='rate':
            return httpx.Response(429)
        return httpx.Response(200,json={'model':'wrong','choices':[{'finish_reason':'stop'}]})
    g=pilot.Guard(engine,httpx.MockTransport(dispatch),{'calls':[]})
    g.reserve('technical:0')
    url='https://example.invalid/' if failure=='wrong_host' else pilot.ENDPOINT
    with pytest.raises((RuntimeError,ValueError,httpx.ReadTimeout)):
        g.client.post(url,json={'messages':[{'content':'offline'}],'model':'other' if failure=='wrong_input' else pilot.ai_summary.GROQ_MODEL})
    with pytest.raises(RuntimeError):
        g.reserve('technical:0')
    with pytest.raises(RuntimeError):
        g.client.post(pilot.ENDPOINT,json={})
    assert len(sent)==int(failure not in ('wrong_host','wrong_input'))
    assert g.audit['calls'][0]['attempted']==bool(sent)


def test_no_ambient_access(engine,monkeypatch):
    monkeypatch.setenv('DATA_MODE','stored')
    monkeypatch.setenv('GROQ_API_KEY','fake')
    monkeypatch.setenv('RESEARCH_LLM_ENABLED','true')
    assert not provider.enabled()
    g=pilot.Guard(engine,None,{'calls':[]})
    g.blocked=True
    with pytest.raises(RuntimeError):
        g.reserve('technical:0')
    assert not g.audit['calls']
    with pytest.raises(PermissionError):
        pilot.offline_except_dispatch('socket.connect',(SimpleNamespace(family=socket.AF_INET),('127.0.0.1',443)))
    with pytest.raises(PermissionError):
        pilot.offline_except_dispatch('socket.getaddrinfo',('api.groq.com',443))


def test_local_replay_only(monkeypatch):
    monkeypatch.setenv('RESEARCH_REPLAY_ONLY','true')
    monkeypatch.setenv('DATA_MODE','stored')
    monkeypatch.setenv('DEPLOYMENT_MODE','local')
    assert cp.can_replay() and not cp.enabled()
    monkeypatch.setenv('DEPLOYMENT_MODE','public_demo')
    assert not cp.can_replay()


def test_empty_selection_is_fallback(engine,monkeypatch):
    monkeypatch.setattr(supervisor.universe,'names',lambda e: {'AAPL':'Apple'})
    req=pilot.question(0)
    state=ResearchState(request=req,plan=supervisor.plan(engine,req),analysis_cutoff=req.cutoff,limits=Limits())
    budget=Budget(state.limits)
    results=[ToolResult(name='technical_summary',domain='technical',status='ok',
                        data={'AAPL':{'latest':{'date':'2026-12-18','rsi_14':45.}}})]
    analyst,_=investigate(engine,state,ToolRegistry(engine,state,budget),budget,'technical',results,
                          complete=lambda *a,**kw:{'findings':[]})
    assert analyst.status!='completed'
    assert all(f.origin=='deterministic_fallback' for f in analyst.findings)


def test_mixed_validation_retains_model_origin(engine,monkeypatch):
    monkeypatch.setattr(supervisor.universe,'names',lambda e: {'AAPL':'Apple'})
    req=pilot.question(0)
    state=ResearchState(request=req,plan=supervisor.plan(engine,req),analysis_cutoff=req.cutoff,limits=Limits())
    budget=Budget(state.limits)
    results=[ToolResult(name='technical_summary',domain='technical',status='ok',
                        data={'AAPL':{'latest':{'date':'2026-12-18','rsi_14':45.}}})]
    def select(*args,**kwargs):
        item=dict(evidence_id=args[-1]['evidence'][0]['id'],company='AAPL',interpretation='observe')
        return {'findings':[item,dict(item,interpretation='momentum_high')]}
    analyst,_=investigate(engine,state,ToolRegistry(engine,state,budget),budget,'technical',results,complete=select)
    assert analyst.status=='partial' and len(analyst.rejected)==1
    assert [f.origin for f in analyst.findings]==['groq']


def test_pinned_filing_cache_ignores_only_runtime_measurements(engine,monkeypatch):
    from backend.agents import cache
    monkeypatch.setattr(supervisor.universe,'names',lambda e: {'AAPL':'Apple'})
    req=pilot.question(3)
    result=ToolResult(name='filing_search',domain='fundamental',status='ok',
        data={'AAPL':{'diagnostics':{'elapsed_ms':180,'embedding_ms':21,'strategy':'hybrid'},
                      'passages':[{'original_text':'eligible supplier disclosure'}]}})
    state=ResearchState(request=req,plan=supervisor.plan(engine,req),analysis_cutoff=req.cutoff,
                        limits=Limits(),results=[result],filing_snapshot={'corpus_version':'v1'})
    first=cache.key_for(state)
    state.results[0].data['AAPL']['diagnostics'].update(elapsed_ms=149,embedding_ms=19)
    assert cache.key_for(state)==first
    for field,value in [('diagnostics',{'strategy':'other'}),('passages',[{'original_text':'revised'}])]:
        changed=state.model_copy(deep=True)
        changed.results[0].data['AAPL'][field]=value
        assert cache.key_for(changed)!=first
    state.filing_snapshot['corpus_version']='v2'
    assert cache.key_for(state)!=first


def test_truncated_output_charges_tokens_and_closes_transport(engine):
    def respond(request):
        return httpx.Response(200,json={'model':pilot.ai_summary.GROQ_MODEL,
            'choices':[{'finish_reason':'length'}],'usage':{'total_tokens':4999}})
    g=pilot.Guard(engine,httpx.MockTransport(respond),{'calls':[]})
    g.reserve('technical:0')
    with pytest.raises(ValueError,match='Incomplete'):
        g.client.post(pilot.ENDPOINT,json={'messages':[{'content':'offline'}],'model':pilot.ai_summary.GROQ_MODEL})
    assert g.stopped
    with engine.connect() as c:
        assert sorted(c.scalars(select(NewsUsage.searches).where(NewsUsage.period.like('t%'))))==[4999,4999]


def test_remaining_cases_refuse_any_ambiguous_or_extra_attempt():
    counts=[1,1,2,2,1]
    ledger={f'gp1:{kind}':7 for kind in ('logical','http')}
    calls=[]
    for i,n in enumerate(counts):
        for kind in ('logical','http'):
            ledger[f'gp1:{i}:{kind}']=n
        calls.extend(dict(workflow=pilot.CASES[i][0],attempted=True,status=200,
                          model=pilot.ai_summary.GROQ_MODEL,finish='stop') for _ in range(n))
    calls[-1]['finish']='length'
    audit=dict(workflows=[dict(name=c[0],replay=True) for c in pilot.CASES[:5]],
               calls=calls,repeat=dict(transport_delta=0,calls=0))
    pilot.check_remaining(ledger,audit)
    with pytest.raises(RuntimeError):
        pilot.check_remaining({**ledger,'gp1:5:logical':1},audit)
    calls[-1]['status']='ambiguous'
    with pytest.raises(RuntimeError):
        pilot.check_remaining(ledger,audit)


def test_followup_keeps_restored_provider_balances(engine, monkeypatch):
    from datetime import datetime, timezone
    from backend.agents.budgets import BudgetExceeded
    from scripts.groq_followup import Followup

    now = datetime.now(timezone.utc)
    monthly = now.strftime('lm:%Y%m')
    with engine.begin() as c:
        c.execute(NewsUsage.__table__.insert().values(period=monthly, searches=13))
    monkeypatch.setenv('RESEARCH_LLM_MONTHLY_LIMIT', '14')
    token = provider.pilot_transport.set(Followup(engine, None, {'calls': []}, None))
    try:
        provider.account(engine)
        provider.account(engine, tokens=51)
        with pytest.raises(BudgetExceeded):
            provider.account(engine)
    finally:
        provider.pilot_transport.reset(token)
    with engine.connect() as c:
        balances = dict(c.execute(select(NewsUsage.period, NewsUsage.searches)).all())
    assert balances[monthly] == 13 and balances['g2' + monthly] == 1
    assert balances[now.strftime('g2tm:%Y%m')] == 51


def test_followup_has_its_own_six_case_ceiling(engine):
    from scripts.groq_followup import Followup, ORDER, counters

    guard = Followup(engine, None, {'calls': []}, None)
    pilot.charge(engine, 0, 'http')
    for kind in ('logical', 'http'):
        for guard.index in ORDER:
            for _ in range(pilot.CASES[guard.index][2]):
                guard.charge(kind)
            with pytest.raises(RuntimeError):
                guard.charge(kind)
        guard.index = 5
        with pytest.raises(RuntimeError):
            guard.charge(kind)
        assert counters(engine)['gp2:' + kind] == 13
    with engine.connect() as c:
        assert c.scalar(select(NewsUsage.searches).where(NewsUsage.period == 'gp1:http')) == 1


def test_followup_preserves_production_prompt_and_blocks_drift(engine, monkeypatch):
    from scripts import groq_followup as follow

    monkeypatch.setattr(follow, 'identity', lambda *args: {})
    audit = dict(calls=[], signatures={}, sources={}, target=follow.DRY)
    guard = follow.Followup(engine, None, audit, None)
    row = dict(company='AAPL', domain='technical', id='ev_1', allowed=['observe'])
    context = dict(objective=pilot.CASES[0][3], companies=['AAPL'], domain='technical', evidence=[row])
    assert guard.prepare('system', context, 'technical', 'technical:0') == ('system', context)
    guard.expected = audit['signatures'].copy()
    with pytest.raises(RuntimeError):
        guard.prepare('system', context, 'technical', 'technical:1')
    row['id'] = 'changed'
    with pytest.raises(RuntimeError, match='drift'):
        guard.prepare('system', context, 'technical', 'technical:0')
    with pytest.raises(RuntimeError):
        guard.reserve('technical:0')
    assert not follow.counters(engine)
