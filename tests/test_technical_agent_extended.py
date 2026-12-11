from datetime import datetime,timezone
import pytest
from pydantic import ValidationError
from backend.agents.state import ResearchRequest,ToolResult
from backend.agents.validation import evidence_for,allowed,validate_findings


def test_pattern_evidence_requires_confirmation_within_cutoff():
    def result(status='confirmed',stamp='2026-06-30T20:00:00+00:00',kind='double_bottom'):
        return ToolResult(name='technical_patterns',domain='technical',status='ok',data={'DEMO':{
            'analysis_cutoff':'2026-06-30T20:00:00+00:00','analysis':{'patterns':[{
                'kind':kind,'status':status,'confirmation_timestamp':stamp,'confirmation_date':'2026-06-30'}]}}})
    eligible=evidence_for([result()]);assert len(eligible)==1 and allowed(eligible[0],'pattern_observation')
    for value in [result('candidate'),result('invalidated'),result(stamp='2026-07-01T20:00:00+00:00'),
        result(stamp='2026-06-30T20:00:00'),result(kind='guaranteed_profit')]:assert evidence_for([value])==[]
    accepted,rejected=validate_findings([{'evidence_id':eligible[0].id,'company':'DEMO','interpretation':'pattern_observation','expected_return':20}],eligible,'technical','groq')
    assert not accepted and rejected


def test_explicit_synthetic_research_scope(monkeypatch):
    for kwargs in ({'companies':['AAPL']},{'companies':['DEMO','AAPL']},{'companies':[]}):
        with pytest.raises(ValidationError):ResearchRequest(question='Analyze momentum',technical_demo=True,**kwargs)
    assert ResearchRequest(question='Analyze DEMO momentum',companies=['DEMO'],technical_demo=True).technical_demo
    monkeypatch.setenv('DATA_MODE','live')
    with pytest.raises(ValidationError):ResearchRequest(question='Analyze DEMO',companies=['DEMO'],technical_demo=True)


def test_actual_synthetic_tools_and_evidence_provenance():
    from sqlalchemy import create_engine
    from backend.migrations import upgrade
    from backend.agents.state import ResearchState,Limits
    from backend.agents.supervisor import plan
    from backend.agents.tools import ToolRegistry
    from backend.agents.budgets import Budget
    database=create_engine('sqlite://');upgrade(database)
    request=ResearchRequest(question='Analyze DEMO chart patterns and momentum',companies=['DEMO'],domains=['technical'],technical_demo=True)
    state=ResearchState(request=request,plan=plan(database,request),analysis_cutoff=datetime(2026,7,1,tzinfo=timezone.utc),limits=Limits())
    registry=ToolRegistry(database,state,Budget(state.limits))
    report=registry.execute('technical',{'name':'technical_patterns','companies':['DEMO']})
    assert report.status=='ok' and report.data['DEMO']['analysis']['pivots']
    evidence=evidence_for([report]);rsi=next(e for e in evidence if e.metric=='rsi_14')
    assert rsi.provenance['synthetic'] and rsi.provenance['provider']=='fictional DEMO OHLCV'
    structure=next(e for e in evidence if e.metric=='trend_structure')
    assert allowed(structure,'structure_observation') and structure.provenance['pivots']
    with pytest.raises(ValueError):registry.validate_call('fundamental',{'name':'technical_patterns','companies':['DEMO']})
    with pytest.raises(ValueError):registry.validate_call('technical',{'name':'technical_patterns','companies':['AAPL']})
    database.dispose()


def test_structure_and_candles_reject_future_confirmation():
    future='2026-07-01T20:00:00+00:00'
    result=ToolResult(name='technical_structure',domain='technical',status='ok',data={'DEMO':{
        'analysis_cutoff':'2026-06-30T20:00:00+00:00','analysis':{'trend_structure':'higher_highs_higher_lows',
            'pivots':[{'confirmation_timestamp':future}],
            'events':[{'kind':'breakout','confirmation_timestamp':future}],
            'candlesticks':[{'kind':'hammer','confirmation_timestamp':future}]}}})
    assert evidence_for([result])==[]


@pytest.mark.parametrize('question',['What is stochastic?','What is CCI?','What is Williams %R?',
    'What is ROC?','What is CMF?','What is VPT?','What is ADL?'])
def test_new_indicator_education_is_provider_free(question):
    from sqlalchemy import create_engine
    from backend.models import Base
    from backend.question_routing import answer
    from backend.schemas import AskRequest
    database=create_engine('sqlite://');Base.metadata.create_all(database)
    result=answer(database,AskRequest(question=question))
    assert result['answer_kind']=='educational' and result['llm_source']=='rule'
    database.dispose()
