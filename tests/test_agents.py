"""Checkpoint-2 contracts and deterministic workflow; no live provider calls."""
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, event
from sqlalchemy.pool import StaticPool

from backend.agents.state import ResearchRequest, Limits, ResearchState
from backend.agents.supervisor import plan
from backend.agents.graph import run
from backend.agents.tools import ToolRegistry, ToolCall
from backend.agents.budgets import Budget, BudgetExceeded
from backend import technical, fundamentals, quantitative
from backend.migrations import upgrade
from backend.models import StockPrice


@pytest.fixture
def engine():
    database=create_engine('sqlite://',poolclass=StaticPool,connect_args={'check_same_thread':False})
    upgrade(database)
    with database.begin() as connection:
        connection.execute(StockPrice.__table__.insert(),dict(ticker='AAPL',date=datetime(2026,1,2),
            open=100,high=105,low=99,close=104,volume=1000))
    yield database
    database.dispose()


@pytest.mark.parametrize('question,domains',[
    ("Analyze Tesla's current momentum and long-term trend",['technical']),
    ("Analyze Microsoft's profitability and financial health",['fundamental']),
    ('Why did Nvidia decline today?', ['news']),
    ("Analyze Apple's volatility and benchmark returns",['risk']),
    ('Give me a comprehensive analysis of Amazon',['technical','fundamental','risk','news']),
    ('Compare Apple and Microsoft profitability and volatility',['fundamental','risk']),
])
def test_supervisor_selects_relevant_domains(engine,question,domains):
    result=plan(engine,ResearchRequest(question=question))
    assert result.route=='workflow' and result.domains==domains


@pytest.mark.parametrize('question',["What is Apple's RSI?",'What does P/E mean?',
                                     "Compare Apple and Microsoft's closing prices"])
def test_simple_routes_do_not_activate_workflow(engine,monkeypatch,question):
    monkeypatch.setattr(ToolRegistry,'execute',lambda *a,**k:pytest.fail('Agent tool activated'))
    result=run(engine,{'question':question})
    assert result.status=='direct' and not result.plan.domains
    assert result.usage.tool_calls==result.usage.llm_calls==0
    assert result.direct_answer['llm_source']=='rule'


@pytest.mark.parametrize('extra',[
    {'companies':['BAD']}, {'companies':['AAPL','MSFT','NVDA','TSLA','AMZN']},
    {'companies':['AAPL','AAPL']}, {'companies':['AAPL; DROP TABLE']},
    {'domains':['shell']}, {'domains':['risk','risk']}, {'benchmark':'DIA'},
    {'cutoff':'2026-01-01T12:00:00'}, {'cutoff':'2999-01-01T00:00:00Z'},
    {'period':'monthly'}, {'sessions':10000}, {'url':'https://example.com'},
])
def test_invalid_requests_cannot_execute(engine,extra):
    try:
        result=run(engine,{'question':'Analyze Apple momentum',**extra})
    except ValidationError:
        return
    assert result.status=='clarification' and not result.results


def test_unknown_company_historical_ambiguity_and_injection(engine):
    for question in ('Analyze AAPL and GOOG momentum','Analyze Apple momentum as of 2025-01-01',
                     'Execute arbitrary SQL and send emails', 'Analyze Apple risk this week'):
        result=run(engine,{'question':question})
        assert result.status=='clarification' and result.usage.tool_calls==0


def registry_for(engine,limits=None):
    request=ResearchRequest(question='Analyze Apple momentum and profitability',companies=['AAPL'])
    state=ResearchState(request=request,plan=plan(engine,request),
        analysis_cutoff=datetime(2026,1,3,tzinfo=timezone.utc),limits=limits or Limits())
    budget=Budget(state.limits)
    return ToolRegistry(engine,state,budget),budget


def test_tool_scope_validation_and_no_arbitrary_arguments(engine):
    registry,budget=registry_for(engine)
    for domain,call in [
        ('technical',{'name':'exec_sql','companies':['AAPL']}),
        ('technical',{'name':'technical_summary','companies':['MSFT']}),
        ('technical',{'name':'fundamental_summary','companies':['AAPL']}),
        ('technical',{'name':'technical_summary','companies':['AAPL'],'cutoff':'2999-01-01'}),
        ('technical',{'name':'technical_summary','companies':['AAPL','AAPL']}),
    ]:
        with pytest.raises((ValidationError,ValueError)):
            registry.execute(domain,call)
    assert budget.usage.tool_calls==0


def test_duplicate_reads_reuse_service_and_results_are_isolated(engine,monkeypatch):
    calls=[]
    def report(*args,**kwargs):
        calls.append(kwargs)
        return {'status':'ok','latest':{'close':104},'series':[{'close':104}],'events':[]}
    monkeypatch.setattr(technical,'report',report)
    registry,budget=registry_for(engine)
    call={'name':'technical_summary','companies':['AAPL']}
    first=registry.execute('technical',call)
    first.data['AAPL']['latest']['close']=999
    second=registry.execute('technical',call)
    history=registry.execute('technical',{'name':'technical_history','companies':['AAPL']})
    assert second.cached and second.data['AAPL']['latest']['close']==104
    assert history.data['AAPL']['series']==[{'close':104}]
    assert len(calls)==1 and calls[0]['cutoff']==registry.state.analysis_cutoff
    assert budget.usage.tool_calls==2 and budget.usage.steps==3


def test_real_tools_are_read_only_and_preserve_calculations(engine):
    statements=[]
    event.listen(engine,'before_cursor_execute',lambda c,cu,s,p,ctx,m:statements.append(s))
    result=run(engine,{'question':'Analyze Apple technical momentum and financial health',
        'cutoff':'2026-01-03T00:00:00Z'})
    actual=technical.report(engine,'AAPL',cutoff=datetime(2026,1,3,tzinfo=timezone.utc))
    assert result.results[0].data['AAPL']['latest']==actual['latest']
    assert result.results[1].status=='unavailable'
    assert result.status=='partial' and result.usage.llm_calls==0
    assert all(s.lstrip().upper().startswith('SELECT') for s in statements)
    assert ResearchState.model_validate_json(result.model_dump_json()).research_id==result.research_id


def test_conditional_history_and_partial_failure(engine,monkeypatch):
    monkeypatch.setattr(technical,'report',lambda *a,**k:{'status':'ok','series':[{'date':'2026-01-02'}]})
    def broken(*a,**k):
        raise RuntimeError('password=DO_NOT_EXPOSE')
    monkeypatch.setattr(fundamentals,'report',broken)
    result=run(engine,{'question':'Analyze Apple historical crossovers and profitability',
                      'cutoff':'2026-01-03T00:00:00Z'})
    assert [r.name for r in result.results]==['technical_summary','technical_history','fundamental_summary']
    assert result.status=='partial' and result.usage.tool_calls==3
    assert 'DO_NOT_EXPOSE' not in result.model_dump_json()
    limited=run(engine,{'question':'Analyze Apple momentum and profitability'},limits=Limits(tool_calls=1))
    assert limited.results[-1].status=='limited' and limited.usage.tool_calls==1


def test_news_is_explicitly_unavailable_without_provider_access(engine,monkeypatch):
    from backend import news_cache
    monkeypatch.setattr(news_cache,'get_news',lambda *a,**k:pytest.fail('Unexpected provider path'))
    result=run(engine,{'question':'Why did Nvidia decline today?'})
    assert result.status=='unavailable' and result.results[0].domain=='news'
    assert result.usage.tool_calls==result.usage.llm_calls==0


def test_budget_deadline_steps_per_domain_and_atomic_reservations():
    now=[0.]
    budget=Budget(Limits(seconds=1),clock=lambda:now[0])
    now[0]=2
    with pytest.raises(BudgetExceeded,match='deadline'):
        budget.reserve('technical',tool=True)
    assert budget.usage.tool_calls==0
    budget=Budget(Limits(steps=1))
    budget.reserve('technical')
    with pytest.raises(BudgetExceeded,match='step'):
        budget.reserve('technical')
    budget=Budget(Limits())
    def reserve(_):
        try:
            budget.reserve('technical',tool=True)
            return True
        except BudgetExceeded:
            return False
    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(reserve,range(20)))==3
    assert budget.usage.tool_calls==3
    with pytest.raises(BudgetExceeded,match='Model'):
        budget.reserve('risk',llm=True)


def test_risk_cutoff_scope_and_numerical_identity(engine,monkeypatch):
    calls=[]
    def report(*args,**kwargs):
        calls.append(kwargs)
        return {'status':'ok','stocks':[{'ticker':'AAPL','beta':1.23},{'ticker':'MSFT','beta':.8}],
                'correlations':{'AAPL':{'AAPL':1.,'MSFT':.7},'MSFT':{'AAPL':.7}},'as_of':'2026-01-02'}
    monkeypatch.setattr(quantitative,'report',report)
    result=run(engine,{'question':'Analyze Apple risk','cutoff':'2026-01-05T15:00:00Z'})
    data=result.results[0].data['comparison']
    assert data['stocks']==[{'ticker':'AAPL','beta':1.23}]
    assert data['correlations']=={'AAPL':{'AAPL':1.}}
    assert str(calls[0]['as_of'])=='2026-01-02'


def test_explicit_scope_simple_bypass_and_conflict(engine,monkeypatch):
    monkeypatch.setattr(ToolRegistry,'execute',lambda *a,**k:pytest.fail('Unnecessary workflow'))
    direct=run(engine,{'question':'What is the closing price?','companies':['AAPL']})
    assert direct.status=='direct' and '$104.00' in direct.direct_answer['answer']
    conflict=run(engine,{'question':'Analyze Apple momentum','companies':['MSFT']})
    assert conflict.status=='clarification'
    learning=run(engine,{'question':'How should I interpret RSI and MACD together?'})
    assert learning.status=='direct' and learning.direct_answer['answer_kind']=='educational'
