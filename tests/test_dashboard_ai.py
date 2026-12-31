import json
from pathlib import Path

import httpx
import pytest
from sqlalchemy import create_engine, select

from backend import news, technical
from backend.agents import ondemand as ai
from backend.agents.budgets import BudgetExceeded
from backend.models import Base, NewsUsage


@pytest.fixture
def db(tmp_path, monkeypatch):
    db = create_engine('sqlite:///'+str(tmp_path/'dashboard.db'))
    Base.metadata.create_all(db)
    monkeypatch.setenv('DEPLOYMENT_MODE','local')
    monkeypatch.setenv('ASK_AI','enabled')
    monkeypatch.setenv('GROQ_MODEL',ai.MODEL)
    monkeypatch.setenv('RESEARCH_API_KEY','fake')
    monkeypatch.setenv('DATA_MODE','stored')
    monkeypatch.setattr(ai,'writer',lambda url: db)
    original = Path.read_text
    monkeypatch.setattr(Path,'read_text',lambda p,*a,**kw: 'fake' if str(p)=='/srv/keys/groq' else original(p,*a,**kw))
    yield db
    db.dispose()


def test_ask_cache_and_budget(db,monkeypatch):
    calls = []
    def reply(req):
        assert str(req.url)==ai.URL and req.method=='POST'
        calls.append(req)
        body = json.loads(req.content)
        context = json.loads(body['messages'][1]['content'])
        assert body['model']==ai.MODEL and not context['tools']
        e = next(e for e in context['evidence'] if e['metric']=='distance_sma_200_pct')
        out = dict(findings=[dict(evidence_id=e['id'],company='AAPL',interpretation='above_average')])
        return httpx.Response(200,json=dict(usage=dict(total_tokens=111),
            choices=[dict(finish_reason='stop',message=dict(content=json.dumps(out)))]))
    def transport(**kw):
        assert kw['retries']==0 and not kw['trust_env']
        return httpx.MockTransport(reply)
    monkeypatch.setattr(httpx,'HTTPTransport',transport)
    monkeypatch.setattr(technical,'report',lambda *a,**kw:dict(status='ok',latest={
        'date':'2026-01-02','distance_sma_200_pct':3.,'rsi_14':72.}))
    question = dict(question='Analyze Apple momentum',companies=['AAPL'])
    first = ai.analyze(db,question)
    assert first.usage.tokens==111 and first.generation_mode=='groq_selected_server_rendered',first.warnings
    assert ai.analyze(db,question).cache_hit
    with db.connect() as c:
        assert sorted(c.scalars(select(NewsUsage.searches)))==[1,1,111,111]
    monkeypatch.setenv('RESEARCH_LLM_DAILY_LIMIT','1')
    blocked = ai.analyze(db,dict(question='Analyze Apple momentum now',companies=['AAPL']))
    assert 'limit' in blocked.warnings[0] and len(calls)==1
    assert ai.provider.dashboard() is None


def test_uncertain_and_token_ceiling(db,monkeypatch):
    monkeypatch.setenv('RESEARCH_LLM_DAILY_LIMIT','200')
    assert list(ai.periods(ai.datetime.now()).values())[0]==20
    monkeypatch.setenv('ASK_DAILY_TOKENS','50')
    guard=ai.Dashboard(db)
    req=httpx.Request('POST',ai.URL)
    with db.connect() as c, pytest.raises(BudgetExceeded):
        guard.dispatch(c,req,51)
    assert guard.attempts==0
    def fail(req):
        raise httpx.ReadTimeout('timeout')
    monkeypatch.setattr(httpx,'HTTPTransport',lambda **kw:httpx.MockTransport(fail))
    with db.connect() as c, pytest.raises(httpx.ReadTimeout):
        guard.dispatch(c,req,30)
    with db.connect() as c, pytest.raises(BudgetExceeded,match='Unresolved'):
        ai.Dashboard(db).dispatch(c,req,10)
    assert guard.attempts==1


def test_article_filters():
    for url,title in [('https://www.microsoft.com/events/x','Microsoft cloud week'),
                      ('https://example.com/p','Microsoft events'),
                      ('https://example.com/p','Sponsored investment opportunity'),
                      ('https://instagram.com/post','Apple shares updates')]:
        assert not news.is_article(url,title)
    assert news.is_article('https://example.com/x','Apple agrees Micron deal')
    assert news.story_key('Apple agrees Micron deal | Wire')==news.story_key('Apple agrees Micron deal - Daily')
