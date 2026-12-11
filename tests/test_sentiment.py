from datetime import datetime,timedelta,timezone
import json
import pytest
from sqlalchemy import create_engine,select,text
from sqlalchemy.pool import StaticPool
from backend.models import Base,NewsObservation,NewsSentiment
from backend import news
from backend.sentiment import observations,service
from backend.sentiment.demo import FixtureClassifier
from backend.sentiment.inference import LocalSentiment,SentimentUnavailable,MANIFEST

NOW=datetime(2026,6,30,20,tzinfo=timezone.utc)


def test_price_context_bounds_company_closed_session_and_gaps(database):
    from backend.models import StockPrice
    with database.begin() as connection:
        connection.execute(StockPrice.__table__.insert(),[
            {'ticker':ticker,'date':datetime(2026,6,day),'open':100.,'high':101.,'low':99.,'close':close,'volume':1000}
            for ticker,day,close in [('DEMO',26,100.),('DEMO',29,101.),('DEMO',30,102.),('OTHER',26,999.)]])
    result=service.price_context(database,['DEMO'],start=datetime(2026,6,26,tzinfo=timezone.utc),
        cutoff=datetime(2026,6,29,15,tzinfo=timezone.utc))
    assert result=={'DEMO':{'2026-06-26':100.}} # Monday's session has not closed.
    assert '2026-06-27' not in result['DEMO'] # No weekend fill.


@pytest.fixture
def database():
    db=create_engine('sqlite://',poolclass=StaticPool,connect_args={'check_same_thread':False});Base.metadata.create_all(db)
    token=news.company_context.set({'DEMO':'DEMO Learning Company','OTHER':'Other Fictional Company'})
    yield db
    news.company_context.reset(token);db.dispose()


def article(**kwargs):
    return {'title':'DEMO earnings increased after strong demand','content':'DEMO reported higher profit.',
        'url':'https://example.invalid/story?utm_source=x','published_date':(NOW-timedelta(hours=1)).isoformat(),
        'retrieval_provider':'fixture',**kwargs}


def test_persistence_versions_cache_independence_and_duplicates(database):
    first=observations.record(database,'DEMO',[article()],observed_at=NOW,synthetic=True)
    assert len(first['added'])==1
    assert not observations.record(database,'DEMO',[article()],observed_at=NOW+timedelta(hours=1),synthetic=True)['added']
    second=observations.record(database,'DEMO',[article(content='DEMO corrected the earlier profit figure.')],observed_at=NOW+timedelta(hours=2),synthetic=True)
    assert len(second['added'])==1
    observations.record(database,'DEMO',[article(url='https://syndicated.invalid/copy')],observed_at=NOW+timedelta(minutes=1),synthetic=True)
    with database.begin() as connection:
        connection.execute(text('DELETE FROM news_cache'))
        rows=connection.execute(select(NewsObservation)).mappings().all()
    assert len(rows)==3 and len({r['event_group'] for r in rows})==1
    assert all('utm_source' not in r['canonical_url'] for r in rows)
    assert len({r['id'] for r in rows})==3


@pytest.mark.parametrize('change',[{'url':'javascript:alert(1)'},{'published_date':'2026-06-30'},
    {'title':'Completely unrelated story','content':'No relevant company'},
    {'published_date':'2099-01-01T00:00:00Z'},{'url':'https://example.invalid/quote/DEMO'}])
def test_invalid_or_unrelated_news_not_persisted(database,change):
    assert observations.record(database,'DEMO',[article(**change)],observed_at=NOW,synthetic=True)['rejected']==1


def test_strict_history_first_observed_and_classified_at(database):
    observations.record(database,'DEMO',[article()],observed_at=NOW,synthetic=True)
    assert not observations.rows(database,['DEMO'],start=NOW-timedelta(days=1),cutoff=NOW-timedelta(minutes=1),synthetic=True)['rows']
    service.classify(database,FixtureClassifier(),now=NOW+timedelta(minutes=2),synthetic=True)
    def report(cutoff,strict=True):return service.report(database,['DEMO'],start=NOW-timedelta(days=1),cutoff=cutoff,synthetic=True,strict=strict)
    early=report(NOW+timedelta(minutes=1));assert early['companies'][0]['days'][-1]['unclassified']==1
    later=report(NOW+timedelta(minutes=3));assert later['companies'][0]['days'][-1]['positive']==1
    assert later['companies'][0]['days'][0]['no_coverage'] and later['companies'][0]['days'][0]['signed_index'] is None
    retro=report(NOW-timedelta(minutes=1),False);assert retro['articles'][0]['classification']
    assert 'Retrospective' in retro['limitations'][-1]


def test_aggregation_duplicates_events_and_model_version_isolation(database):
    observations.record(database,'DEMO',[article(),article(url='https://copy.invalid/story'),
        article(url='https://example.invalid/bad',title='DEMO revenue fell and guidance fell')],observed_at=NOW,synthetic=True)
    assert service.classify(database,FixtureClassifier(),now=NOW,synthetic=True)['classified']==3
    assert service.classify(database,FixtureClassifier(),now=NOW,synthetic=True)['classified']==0
    result=service.report(database,['DEMO'],start=NOW-timedelta(days=1),cutoff=NOW,synthetic=True)
    day=result['companies'][0]['days'][-1]
    assert day['coverage_articles']==3 and day['unique_events']==2
    assert day['positive']==day['negative']==1 and day['signed_index']==0 and day['dispersion']==1
    assert any(e['category']=='revenue_guidance' for a in result['articles'] for e in a['classification']['events'])
    wrong=service.report(database,['DEMO'],start=NOW-timedelta(days=1),cutoff=NOW,synthetic=True,model_version='unrelated')
    assert wrong['companies'][0]['days'][-1]['unclassified']==2
    json.dumps(result,default=str,allow_nan=False)


def test_storage_cap_refuses_without_deleting(database,monkeypatch):
    monkeypatch.setattr(observations,'MAX_COMPANY',1)
    result=observations.record(database,'DEMO',[article(),article(url='https://example.invalid/other')],observed_at=NOW,synthetic=True)
    assert result['status']=='capacity'
    with database.connect() as connection:assert len(connection.execute(select(NewsObservation.id)).all())==1


def test_conflicting_duplicate_labels_are_mixed_not_silently_selected(database):
    observations.record(database,'DEMO',[article(),article(url='https://another.invalid/copy',content='DEMO profit fell.')],observed_at=NOW,synthetic=True)
    service.classify(database,FixtureClassifier(),now=NOW,synthetic=True)
    result=service.report(database,['DEMO'],start=NOW-timedelta(days=1),cutoff=NOW,synthetic=True)
    day=result['companies'][0]['days'][-1]
    assert day['coverage_articles']==2 and day['unique_events']==1 and day['mixed_events']==1
    assert day['positive']==day['negative']==0 and day['abstained']==1 and day['signed_index'] is None
    assert day['article_labels']=={'positive':1,'negative':1}


def test_missing_assets_do_not_download(tmp_path,monkeypatch):
    import urllib.request
    monkeypatch.setattr(urllib.request,'urlopen',lambda *a,**k:pytest.fail('Implicit download'))
    with pytest.raises(SentimentUnavailable):LocalSentiment(tmp_path)
    assert set(MANIFEST['labels'].values())=={'negative','neutral','positive'} and len(MANIFEST['revision'])==40


def test_migration_two_to_current_preserves_existing_cache():
    from backend.migrations import upgrade,require_current,ledger
    from backend.migrations.v001_baseline import Base as One
    from backend.migrations.v002_financials import Base as Two
    database=create_engine('sqlite://');One.metadata.create_all(database);Two.metadata.create_all(database);ledger.metadata.create_all(database)
    with database.begin() as connection:
        connection.execute(ledger.insert(),[{'version':v,'applied_at':NOW} for v in (1,2)])
        connection.execute(text("INSERT INTO news_cache VALUES ('preserved', '{}', 0)"))
    assert upgrade(database)==4;require_current(database)
    with database.connect() as connection:assert connection.scalar(text('SELECT count(*) FROM news_cache'))==1
    assert upgrade(database)==4


def test_fictional_data_cannot_be_assigned_to_actual_companies(database):
    with pytest.raises(ValueError):observations.record(database,'AAPL',[article()],synthetic=True)


def test_api_and_readonly_news_agent_execution(database,monkeypatch):
    from backend.sentiment.demo import seed
    from backend import main
    from fastapi.testclient import TestClient
    from backend.agents.graph import run
    from backend.agents.validation import validate_findings
    seed(database);monkeypatch.setattr(main,'engine',database)
    client=TestClient(main.app)
    spec={'companies':['DEMO'],'synthetic':True,'start':'2026-06-20T00:00:00Z','cutoff':'2026-06-30T23:59:00Z'}
    response=client.post('/sentiment/history',json=spec)
    assert response.status_code==200 and len(response.json()['articles'])==5
    assert client.post('/sentiment/history',json={**spec,'companies':['AAPL']}).status_code==422
    assert client.post('/sentiment/history',json={**spec,'cutoff':'2026-06-30'}).status_code==422
    response=client.post('/ask',json={'question':'Stored sentiment counts','sentiment':spec})
    assert response.status_code==200 and response.json()['answer_kind']=='sentiment' and response.json()['llm_source']=='rule'
    state=run(database,{'question':'Analyze DEMO sentiment coverage','companies':['DEMO'],'domains':['news'],
        'sentiment_demo':True,'cutoff':spec['cutoff']})
    assert state.evidence and state.analysts[0].findings
    assert all(e.metric.startswith('sentiment_') for e in state.evidence)
    assert any(r.name=='news_sentiment' for r in state.results)
    evidence=state.evidence[0]
    accepted,rejected=validate_findings([{'evidence_id':evidence.id,'company':'DEMO','interpretation':'sentiment_observation','predicted_return':5}],state.evidence,'news','groq')
    assert rejected and not accepted


def test_fixture_and_unavailable_model_modes_are_separate(database):
    from backend.sentiment.demo import seed
    seed(database)
    actual=service.report(database,['DEMO'],start=NOW-timedelta(days=12),cutoff=NOW,synthetic=True,model_version='actual-model')
    assert all(a['classification'] is None for a in actual['articles'])
    assert actual['companies'][0]['unique_events']==5
