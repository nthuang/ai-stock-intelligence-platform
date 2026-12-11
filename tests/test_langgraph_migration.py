"""Temporary custom-workflow parity checks; no second production orchestrator."""
from pathlib import Path
import importlib.util

import pytest
from sqlalchemy import create_engine
from backend.migrations import upgrade
from backend.agents.graph import run,WORKFLOW,merge_domains
from backend.agents.framework_tools import scoped_tools
from backend.agents.tools import ToolRegistry
from backend.agents.state import ResearchRequest,ResearchState,Limits
from backend.agents.budgets import Budget
from backend.agents.supervisor import plan
from backend import technical,fundamentals
from datetime import datetime,timezone

spec=importlib.util.spec_from_file_location('custom_reference',Path(__file__).parent/'reference/custom_workflow.py')
reference=importlib.util.module_from_spec(spec);spec.loader.exec_module(reference)


@pytest.fixture
def database(tmp_path):
    engine=create_engine('sqlite:///'+str(tmp_path/'parity.sqlite'))
    upgrade(engine)
    yield engine
    engine.dispose()


@pytest.mark.parametrize('question',[
    'What does P/E mean?', 'Analyze Apple momentum',
    'Analyze Apple momentum and profitability', 'Give me a comprehensive analysis of Apple',
    'Analyze UNKNOWN momentum',
])
def test_custom_workflow_financial_parity(database,monkeypatch,question):
    monkeypatch.setattr(technical,'report',lambda *a,**k:{'status':'ok','latest':{'date':'2026-01-02','rsi_14':72.,'distance_sma_200_pct':3.}})
    monkeypatch.setattr(fundamentals,'report',lambda *a,**k:{'status':'ok','period':'annual','period_end':'2025-12-31',
        'metrics':{'revenue_growth_yoy':{'value':10.,'unit':'%','observation_ids':[]}}})
    request={'question':question,'cutoff':'2026-01-03T00:00:00Z'}
    original=reference.run(database,request);migrated=run(database,request)
    assert migrated.status==original.status
    assert migrated.plan==original.plan
    assert migrated.results==original.results
    assert migrated.evidence==original.evidence
    assert migrated.analysts==original.analysts
    assert migrated.report==original.report
    assert migrated.usage==original.usage
    if original.direct_answer:
        assert migrated.direct_answer['answer']==original.direct_answer['answer']


def test_compiled_nodes_reducers_and_graph_step_bound(database,monkeypatch):
    assert {'supervisor','technical_evidence','fundamental_analyst','synthesis','direct'}<=set(WORKFLOW.nodes)
    assert merge_domains({'risk':[1]},{'technical':[2]})==merge_domains({'technical':[2]},{'risk':[1]})
    monkeypatch.setattr(ToolRegistry,'execute',lambda *a,**k:pytest.fail('Graph limit bypassed'))
    result=run(database,{'question':'Analyze Apple momentum'},graph_limit=2)
    assert result.status=='unavailable' and any('step limit' in w for w in result.warnings)
    assert result.usage.tool_calls==result.usage.llm_calls==0


def test_langchain_tools_cannot_escape_scope(database):
    request=ResearchRequest(question='Analyze Apple momentum')
    state=ResearchState(request=request,plan=plan(database,request),analysis_cutoff=datetime.now(timezone.utc),limits=Limits())
    budget=Budget(state.limits);registry=ToolRegistry(database,state,budget)
    tools=scoped_tools(registry,'technical')
    assert set(tools)=={'technical_summary','technical_history','technical_structure',
                        'technical_patterns','technical_volume','technical_volatility','technical_breakouts'}
    for args in ({'companies':['MSFT']},{'companies':['AAPL'],'sql':'DELETE FROM stock_prices'},
                 {'companies':['AAPL'],'_name':'fundamental_summary'}):
        with pytest.raises(ValueError):tools['technical_summary'].invoke(args)
    assert budget.usage.tool_calls==0


def test_real_chatgroq_runtime_uses_metered_zero_retry_request(database,monkeypatch):
    from groq.resources.chat.completions import Completions
    from groq.types.chat import ChatCompletion
    from backend.agents import provider
    calls=[]
    monkeypatch.setenv('DATA_MODE','live')
    monkeypatch.setenv('RESEARCH_LLM_ENABLED','true')
    monkeypatch.setenv('GROQ_API_KEY','test-only')
    def create(self,**kwargs):
        assert self._client.max_retries==0
        assert kwargs['response_format']=={'type':'json_object'}
        calls.append(kwargs)
        return ChatCompletion(id='test',created=0,model=kwargs['model'],object='chat.completion',
            choices=[{'finish_reason':'stop','index':0,'message':{'role':'assistant','content':'{"findings":[]}'}}],
            usage={'prompt_tokens':3,'completion_tokens':4,'total_tokens':7})
    monkeypatch.setattr(Completions,'create',create)
    budget=Budget(Limits(llm_calls=1))
    assert provider.complete(database,budget,'technical','Return JSON',{})=={'findings':[]}
    assert len(calls)==1 and budget.usage.llm_calls==1 and budget.usage.tokens==7
