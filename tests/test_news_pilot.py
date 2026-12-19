import json
import httpx
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.pool import StaticPool
from backend import news_cache
from backend.models import Base, NewsObservation
from scripts import news_pilot as pilot


@pytest.fixture
def engine(monkeypatch):
    monkeypatch.setenv('DATA_MODE', 'live')
    monkeypatch.setenv('NEWS_ENABLED', 'true')
    monkeypatch.setenv('TAVILY_API_KEY', 'offline-only')
    e = create_engine('sqlite://', poolclass=StaticPool, connect_args={'check_same_thread':False})
    Base.metadata.create_all(e)
    return e


@pytest.mark.parametrize('stage', ['tavily', 'rss'])
def test_charge_and_scope(engine, stage):
    audit, calls = {}, []
    def dispatch(req):
        ticker = list(pilot.QUERIES)[len(calls)]
        calls.append(ticker)
        assert len(audit['attempts']) == len(calls)
        if stage == 'tavily':
            assert req.method == 'POST' and str(req.url) == pilot.TAVILY
            assert json.loads(req.content)['query'] == pilot.QUERIES[ticker]
            return httpx.Response(200, json={'results':[dict(title=ticker+' sales',content='Example',
                url='https://example.org/'+ticker, published_date=audit['day']+'T16:00:00Z')]})
        assert req.method == 'GET' and str(req.url).split('?')[0] == pilot.RSS
        assert dict(req.url.params) == dict(s=ticker, region='US', lang='en-US')
        assert 'authorization' not in req.headers
        item = f'<item><title>{ticker} outlook</title><link>https://example.org/{ticker}?utm_medium=foo</link><pubDate>Fri, 02 Jan 2026 12:00:00 GMT</pubDate></item>'
        return httpx.Response(200, content='<rss><channel>'+item*2+'<item><title>Other</title></item></channel></rss>')
    mock = httpx.MockTransport(dispatch)
    pilot.collect(engine, stage, audit, mock)
    assert len(calls) == 3 and 'offline-only' not in str(audit)
    with engine.connect() as c:
        rows = c.execute(select(NewsObservation.__table__)).mappings().all()
        assert len(rows) == 3
        for r in rows:
            assert r['provenance']['retrieval_provider'] == ('yahoo_rss' if stage == 'rss' else 'tavily')
            assert '?' not in r['canonical_url']
    if stage == 'tavily':
        assert audit['repeat']['reused_content'] and set(pilot.usage(engine).values()) == {3}
        assert news_cache.get_news(engine, 'AAPL', '2020-01-02', cache_only=True)['status'] == 'cache_miss'
        assert pilot.usage(engine) == audit['usage_after']
    else:
        assert all(r['unrelated']==r['duplicates']==1 for r in audit['results'])
    with pytest.raises(RuntimeError, match='reserved'):
        pilot.collect(engine, stage, {}, mock)
    assert len(calls) == 3


@pytest.mark.parametrize('stage', ['tavily','rss'])
@pytest.mark.parametrize('status', [302, 403, 429, 503])
def test_no_retry_redirect_or_fallback(engine, stage, status):
    calls = []
    def denied(request):
        calls.append(request)
        return httpx.Response(status, headers={'Location':'https://example.org/'})
    mock = httpx.MockTransport(denied)
    with pytest.raises((RuntimeError, httpx.HTTPError)):
        pilot.collect(engine, stage, {}, mock)
    with pytest.raises(RuntimeError, match='reserved'):
        pilot.collect(engine, stage, {}, mock)
    assert len(calls) == 1


def test_stored_news_agent_scopes_citations_and_observation_time(engine, monkeypatch):
    from datetime import datetime, timedelta, timezone
    from backend.agents.graph import run
    from backend.sentiment.observations import record
    monkeypatch.setenv('DATA_MODE', 'stored')
    monkeypatch.setenv('RESEARCH_LLM_ENABLED', 'false')
    monkeypatch.setattr(news_cache, 'get_news', lambda *a, **kw: pytest.fail('Provider path'))
    now = datetime(2026, 1, 3, 15, tzinfo=timezone.utc)
    for ticker in ('AAPL', 'MSFT'):
        item = dict(title=ticker+' announcement', url='https://example.org/'+ticker,
                    published_date=(now-timedelta(days=1)).isoformat(), content='Stored text')
        record(engine, ticker, [item], observed_at=now)
    spec = dict(question='Analyze AAPL news', companies=['AAPL'], domains=['news'])
    state = run(engine, dict(spec, cutoff=now))
    assert state.usage.news_calls == 0 and state.usage.llm_calls == 0
    cited = [e for e in state.evidence if e.metric=='reported_event']
    assert len(cited)==1 and cited[0].company=='AAPL'
    assert cited[0].provenance['url']=='https://example.org/AAPL'
    assert cited[0].provenance['observation_id']
    before = run(engine, dict(spec, cutoff=now-timedelta(seconds=1)))
    assert not any(e.metric=='reported_event' for e in before.evidence)


def test_duplicate_date_does_not_rewrite_original_or_backdate_visibility(engine):
    from datetime import datetime, timedelta, timezone
    from backend.sentiment.observations import record, rows
    now = datetime(2026, 1, 3, 15, tzinfo=timezone.utc)
    article = dict(title='Apple announcement', url='https://example.org/news?utm_source=test',
                   published_date=(now-timedelta(days=1)).isoformat(), content='Example')
    assert record(engine, 'AAPL', [article], observed_at=now)['added']
    changed = dict(article, published_date=(now-timedelta(days=2)).isoformat(), url='https://example.org/news')
    assert not record(engine,'AAPL',[changed],observed_at=now+timedelta(hours=1))['added']
    saved = rows(engine,['AAPL'],start=now-timedelta(days=3),cutoff=now)['rows']
    assert len(saved)==1 and saved[0]['first_observed_at']==now
    assert saved[0]['published_at'].isoformat()==article['published_date']
