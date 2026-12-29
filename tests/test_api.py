from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import StaticPool

from backend import main
from backend.models import Base, StockPrice


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv('NOTIFICATION_API_KEY', 'test-notification-key')
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    from backend.migrations import upgrade
    upgrade(engine)
    monkeypatch.setattr(main, "engine", engine)
    with engine.begin() as connection:
        connection.execute(StockPrice.__table__.insert(), [
            dict(date=datetime(2026, 1, 1), ticker="AAPL", open=100, high=101, low=99,
                 close=100, volume=1000, daily_return_pct=None, signal=None),
            dict(date=datetime(2026, 1, 2), ticker="AAPL", open=100, high=105, low=99,
                 close=104, volume=1100, daily_return_pct=4, signal="BIG_GAIN"),
            dict(date=datetime(2026, 1, 2), ticker="MSFT", open=200, high=201, low=190,
                 close=192, volume=900, daily_return_pct=-4, signal="BIG_DROP"),
        ])
    with TestClient(main.app, headers={'X-Notification-Key': 'test-notification-key'}) as test_client:
        yield test_client
    engine.dispose()


def test_root_endpoint(client):
    assert client.get("/").json()["message"] == "AI Stock Intelligence API is running"


def test_watchlist_and_benchmarks_are_separate_and_removed_history_is_retained(client, monkeypatch):
    from backend import universe
    universe.seed(main.engine)
    assert len(client.get('/watchlist').json()['stocks']) == 5
    assert all(item['status'] == 'unavailable' for item in client.get('/benchmarks').json()['benchmarks'])
    assert client.post('/watchlist', json={'ticker': 'AMD'}).status_code == 403
    monkeypatch.setenv('WATCHLIST_API_KEY', 'watch-test')
    # Demo never enables provider-backed mutations even with a valid key.
    assert client.post('/watchlist', json={'ticker': 'AMD'}, headers={'X-Watchlist-Key': 'watch-test'}).status_code == 403
    monkeypatch.setenv('DATA_MODE', 'live')
    monkeypatch.setattr(main.market_refresh, 'ensure', lambda: None)
    response = client.delete('/watchlist/AAPL', headers={'X-Watchlist-Key': 'watch-test'})
    assert response.status_code == 200
    assert client.get('/stocks?ticker=AAPL').json() == []
    assert all(row['Ticker'] != 'AAPL' for row in client.get('/latest').json())
    with main.engine.connect() as connection:
        assert connection.execute(StockPrice.__table__.select().where(StockPrice.ticker == 'AAPL')).first() is not None
    with main.engine.begin() as connection:
        connection.execute(StockPrice.__table__.insert().values(date=datetime(2026, 1, 2), ticker='SPY',
            open=100, high=105, low=99, close=104, volume=1000, daily_return_pct=4, signal='BIG_GAIN'))
    assert all(row['Ticker'] != 'SPY' for row in client.get('/signals/latest').json())
    assert client.get('/benchmarks').json()['benchmarks'][0]['latest']['Ticker'] == 'SPY'
    monkeypatch.setenv('RESEARCH_API_KEY','api-test-key')
    assert client.get('/ai-summary/latest',headers={'X-Research-Key':'api-test-key'}).json()['quantitative_context']['benchmark'] == 'SPY'


def test_analytics_and_quantitative_ask_do_not_use_news_or_llm(client, monkeypatch):
    from backend import research
    monkeypatch.setattr(research, 'get_news', lambda *a, **k: pytest.fail('Unnecessary news call'))
    monkeypatch.setattr(research.ai_summary, '_get_client', lambda: pytest.fail('Unnecessary LLM call'))
    result = client.get('/analytics?benchmark=QQQ&sessions=5&window=20')
    assert result.status_code == 200
    assert result.json()['benchmark_status'] == 'insufficient_history'
    assert client.get('/analytics?benchmark=BAD').status_code == 422
    assert client.get('/analytics?sessions=9999').status_code == 422
    answer = client.post('/ask', json={'question': 'Which stock has the highest beta relative to SPY?'}).json()
    assert 'unavailable' in answer['answer']
    assert answer['news_status'] == 'not_requested'
    assert answer['llm_source'] == 'rule'


def test_new_stock_is_available_through_existing_api_contracts(client, monkeypatch):
    import pandas as pd
    from backend import universe
    from scripts import fetch_data
    monkeypatch.setenv('DATA_MODE', 'live')
    monkeypatch.setenv('WATCHLIST_API_KEY', 'watch-test')
    monkeypatch.setattr(main.market_refresh, 'ensure', lambda: None)
    monkeypatch.setattr(universe, 'validate_provider', lambda ticker: 'Advanced Micro Devices')
    frame = pd.DataFrame({'Date': [pd.Timestamp('2026-01-02')], 'Ticker': ['AMD'], 'Close': [100.0]})
    monkeypatch.setattr(fetch_data, 'fetch_ticker_data', lambda ticker: frame.copy())
    def store(frame, target_engine):
        with target_engine.begin() as connection:
            connection.execute(StockPrice.__table__.insert().values(date=datetime(2026, 1, 2), ticker='AMD',
                open=99, high=101, low=98, close=100, volume=1000, daily_return_pct=1, signal='NORMAL'))
    monkeypatch.setattr(fetch_data, 'upsert_to_postgres', store)
    assert client.post('/watchlist', json={'ticker': 'AMD'}, headers={'X-Watchlist-Key': 'watch-test'}).status_code == 201
    assert client.get('/stocks?ticker=AMD').json()[0]['Ticker'] == 'AMD'
    assert 'AMD' in client.get('/tickers').json()['tickers']
    monkeypatch.setenv('RESEARCH_API_KEY','api-test-key')
    answer = client.post('/ask', json={'question': 'What is AMD closing price?'},headers={'X-Research-Key':'api-test-key'}).json()
    assert '$100.00' in answer['answer'] and 'Unsupported' not in answer['answer']
    news = client.post('/stock-news', json={'ticker': 'AMD', 'date': '2026-01-02'},headers={'X-Research-Key':'api-test-key'}).json()
    assert news['ticker'] == 'AMD' and news['news_status'] == 'snapshot_unavailable'


def test_configured_missing_equity_prevents_fresh_snapshot(client, monkeypatch):
    from backend import universe
    universe.seed(main.engine)
    monkeypatch.setattr(main, 'data_age', lambda value: (0, False))
    assert client.get('/health').json()['stale'] is True
    metadata = main.research_metadata(main.latest_records())
    assert 'NVDA' in metadata['data_freshness']['missing_monitored_tickers']
    assert metadata['stale'] is True


def test_status_never_refreshes_providers(client, monkeypatch):
    monkeypatch.setattr(main.market_refresh, 'ensure', lambda: pytest.fail('Status refreshed provider'))
    result = client.get('/system/status')
    assert result.status_code == 200
    body = result.json()
    assert body['news_budget_utc']['daily']['used'] == 0
    assert body['market']['exchange'] == 'NASDAQ'
    assert body['delivery_records'] == {}
    assert 'counters' in body['process']


def test_observation_only_refresh_reuses_summary(client):
    from backend.models import StockObservation
    assert client.get('/ai-summary/latest').json()['cache_hit'] is False
    with main.engine.begin() as connection:
        connection.execute(StockObservation.__table__.insert(), [
            {'date': datetime(2026, 1, 2), 'ticker': ticker,
             'observed_at': datetime.fromisoformat('2026-01-02T21:30:00+00:00')}
            for ticker in ('AAPL', 'MSFT')])
    assert client.get('/ai-summary/latest').json()['cache_hit'] is True


def test_notifications_cannot_send_previous_session_on_weekend(client, monkeypatch):
    monkeypatch.setattr(main, 'data_age', lambda value: (1, False))
    monkeypatch.setattr(main, 'market_state', lambda: {'market_date': '2026-01-03'})
    result = client.post('/notifications/claim', json={
        'date': '2026-01-02', 'recipient': 'test@example.com'}).json()
    assert result == {'allowed': False, 'reason': 'ineligible_snapshot'}


def test_null_indicators_and_sql_filters(client):
    response = client.get("/stocks?ticker=aapl&start=2026-01-01&end=2026-01-01")
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["MA_30"] is None
    assert response.json()[0]["Daily Return %"] is None


def test_pagination_and_validation(client):
    assert client.get("/stocks?limit=1").json()[0]["Ticker"] == "AAPL"
    assert client.get("/stocks?limit=1&offset=1").json()[0]["Ticker"] == "MSFT"
    assert client.get("/stocks?limit=1001").status_code == 422
    assert client.get("/stocks?offset=-1").status_code == 422
    assert client.get("/stocks?start=2026-02-01&end=2026-01-01").status_code == 422
    assert client.get("/stocks?ticker=UNKNOWN").json() == []


def test_latest_signals_movers_and_tickers(client):
    assert len(client.get("/latest").json()) == 2
    assert len(client.get("/signals").json()) == 2
    assert len(client.get("/signals/latest").json()) == 2
    assert client.get("/tickers").json() == {"tickers": ["AAPL", "MSFT"]}
    movers = client.get("/top-movers").json()
    assert movers["top_gainers"][0]["Ticker"] == "AAPL"
    assert movers["top_losers"][0]["Ticker"] == "MSFT"


def test_stale_data_and_summary_fallback(client):
    health = client.get("/health").json()
    assert health["rows"] == 3
    assert health["stale"] is True
    response = client.get("/ai-summary/latest")
    assert response.status_code == 200
    assert response.json()["stale"] is True
    assert response.json()["llm_source"] == "fallback"


def test_empty_database(client):
    with main.engine.begin() as connection:
        connection.execute(StockPrice.__table__.delete())
    assert client.get("/stocks").json() == []
    assert client.get("/signals").json() == []
    assert client.get("/latest").status_code == 404
    assert client.get("/signals/latest").status_code == 404
    assert client.get("/health").json()["status"] == "degraded"


def test_no_signals_is_consistent_list(client):
    with main.engine.begin() as connection:
        connection.execute(StockPrice.__table__.update().values(signal="NORMAL"))
    assert client.get("/signals/latest").json() == []
    assert client.get("/ai-summary/latest").json()["llm_source"] == "fallback"


def test_database_error_does_not_leak_details(client, monkeypatch):
    def fail(*args, **kwargs):
        raise OperationalError("password=secret", {}, Exception("private host"))
    monkeypatch.setattr(main.engine, "connect", fail)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"detail": "Database temporarily unavailable"}


def test_response_schemas_are_documented(client):
    schema = client.get("/openapi.json").json()
    assert "StockRecord" in schema["components"]["schemas"]
    assert "SummaryResponse" in schema["components"]["schemas"]


def test_normal_market_still_gets_ai_summary(client, monkeypatch):
    captured = []
    def summarize(rows):
        captured.extend(rows)
        return {'summary': 'Modest movement across the snapshot.', 'source': 'groq', 'model': 'test'}
    monkeypatch.setattr(main, 'generate_summary', summarize)
    with main.engine.begin() as connection:
        connection.execute(StockPrice.__table__.update().values(signal='NORMAL'))
    result = client.get('/ai-summary/latest').json()
    assert result['llm_source'] == 'groq'
    assert result['signals'] == []
    assert len(captured) == 2


def test_live_provider_failure_does_not_serve_stale_prices(client, monkeypatch):
    from fastapi import HTTPException
    def fail():
        raise HTTPException(status_code=503, detail='Live refresh unavailable')
    monkeypatch.setattr(main.market_refresh, 'ensure', fail)
    assert client.get('/latest').status_code == 503
    assert client.get('/ai-summary/latest').status_code == 503


def test_ask_quantitative_does_not_request_news(client, monkeypatch):
    from backend import research
    def forbidden(*args, **kwargs):
        raise AssertionError('Quantitative question consumed news credits')
    monkeypatch.setattr(research, 'get_news', forbidden)
    result = client.post('/ask', json={'question': "What is AAPL's latest closing price?"}).json()
    assert '$104.00' in result['answer']
    assert 'MSFT:' not in result['answer']
    assert result['news_status'] == 'not_requested'
    assert result['llm_source'] == 'rule'
    assert result['sources'] == []
    assert result['date'] == '2026-01-02'
    assert 'AAPL' in client.post('/ask', json={'question': 'Which stock performed best today?'}).json()['answer']
    assert 'insufficient history' in client.post('/ask', json={'question': "What is Apple's 30-day moving average?"}).json()['answer']
    assert client.post('/ask', json={'question': ' '}).status_code == 422


def test_ask_news_and_summary_compatibility(client):
    result = client.post('/ask', json={'question': 'Why did Microsoft decline?'}).json()
    assert result['news_status'] == 'offline'
    assert 'unverified' in result['answer']
    assert result['performance'][0]['Ticker'] == 'MSFT'
    summary = client.get('/ai-summary/latest').json()
    assert {'date', 'summary', 'llm_source', 'model', 'stale', 'signals', 'provider_error', 'last_successful_fetch'} <= summary.keys()
    assert len(summary['performance']) == 2
    assert summary['analysis_cutoff'].startswith('2026-01-02')
    assert summary['generated_at']
    assert client.get('/ai-summary/latest').json()['cache_hit'] is True


def test_summary_cache_changes_with_market_data(client, monkeypatch):
    calls = []
    def summarize(rows):
        calls.append(rows)
        return {'summary': 'Observed movements.', 'source': 'groq', 'model': 'fake'}
    monkeypatch.setattr(main, 'generate_summary', summarize)
    assert client.get('/ai-summary/latest').json()['cache_hit'] is False
    assert client.get('/ai-summary/latest').json()['cache_hit'] is True
    with main.engine.begin() as connection:
        connection.execute(StockPrice.__table__.update().where(StockPrice.ticker == 'AAPL').values(close=105))
    assert client.get('/ai-summary/latest').json()['cache_hit'] is False
    assert len(calls) == 2


def test_stale_notifications_are_never_claimed(client):
    result = client.post('/notifications/claim', json={'date': '2026-01-02', 'recipient': 'test@example.com'}).json()
    assert result == {'allowed': False, 'reason': 'ineligible_snapshot'}


def test_legacy_live_prices_never_inherit_timestamp_from_newer_fetch(client, monkeypatch):
    monkeypatch.setenv('DATA_MODE', 'live')
    monkeypatch.setattr(main.market_refresh, 'ensure', lambda: None)
    monkeypatch.setattr(main.market_refresh, 'last_success', '2026-01-03T23:00:00Z')
    monkeypatch.setenv('RESEARCH_API_KEY','api-test-key')
    response = client.post('/stock-news', json={'ticker': 'AAPL', 'date': '2026-01-02'},headers={'X-Research-Key':'api-test-key'}).json()
    assert response['news_status'] == 'snapshot_unavailable'
    assert response['sources'] == [] and response['analysis_cutoff'] is None
    assert response['data_freshness']['session_status'] == 'unknown'
    assert client.get('/health').json()['latest_snapshot_observed_at'] is None


def test_delivery_http_flow_waits_for_close_and_deduplicates(client, monkeypatch):
    from backend.models import StockObservation
    monkeypatch.setattr(main, 'data_age', lambda value: (0, False))
    monkeypatch.setattr(main, 'market_state', lambda: {'market_date': '2026-01-02'})
    with main.engine.begin() as connection:
        connection.execute(StockObservation.__table__.insert(), [
            {'date': datetime(2026, 1, 2), 'ticker': ticker,
             'observed_at': datetime.fromisoformat('2026-01-02T15:00:00+00:00')}
            for ticker in ('AAPL', 'MSFT')])
    payload = {'date': '2026-01-02', 'recipient': 'test@example.com'}
    assert client.post('/notifications/claim', json=payload).json()['allowed'] is False
    with main.engine.begin() as connection:
        connection.execute(StockObservation.__table__.update().values(
            observed_at=datetime.fromisoformat('2026-01-02T21:30:00+00:00')))
    claim = client.post('/notifications/claim', json=payload).json()
    assert claim['allowed'] and 'Daily Market Intelligence' in claim['html']
    assert client.post('/notifications/claim', json=payload).json()['reason'] == 'pending'
    acknowledgment = {'key': claim['key'], 'token': claim['token']}
    assert client.post('/notifications/complete', json=acknowledgment).json() == {'recorded': True}
    assert client.post('/notifications/complete', json=acknowledgment).json() == {'recorded': True}
    assert client.post('/notifications/claim', json=payload).json()['reason'] == 'already_sent'


def test_ask_returns_retrieved_sources_and_cited_explanation(client, monkeypatch):
    import json
    from types import SimpleNamespace
    from backend import research
    article = {'ticker': 'AAPL', 'title': 'Apple earnings', 'url': 'https://example.com/apple',
               'publisher': 'example.com', 'published_date': '2026-01-02T12:00:00Z',
               'content': 'Apple reported earnings.', 'relevance_score': .9}
    monkeypatch.setattr(research, 'get_news', lambda *args, **kwargs: {'status': 'ok', 'articles': [article], 'cache_hit': False})
    content = json.dumps({'overview': 'Apple moved amid earnings reports.',
                          'explanations': [{'source_id': 'S1', 'topic': 'earnings', 'evidence_quote': article['content']}]})
    response = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])
    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kwargs: response)))
    monkeypatch.setattr(research.ai_summary, '_get_client', lambda: fake)
    result = client.post('/ask', json={'question': 'Why did Apple rise?'}).json()
    assert result['news_status'] == 'ok'
    assert result['sources'][0]['url'] == article['url']
    assert '[S1]' in result['answer'] and '$104.00' in result['answer']
    assert result['explanations'][0]['reported_event'] == article['title']
    assert 'content' not in result['sources'][0]


def test_unsupported_ticker_uses_no_news(client, monkeypatch):
    from backend import research
    def forbidden(*args, **kwargs):
        raise AssertionError('Unsupported ticker should not search news')
    monkeypatch.setattr(research, 'get_news', forbidden)
    result = client.post('/ask', json={'question': 'Why did GOOG fall?'}).json()
    assert 'Unsupported ticker' in result['answer']
    assert result['sources'] == []


def test_summary_interprets_breadth_instead_of_repeating_quotes(client):
    result = client.get('/ai-summary/latest').json()
    assert 'close $' not in result['summary']
    assert '1 of 2' in result['summary']
    assert '8.00 percentage points' in result['summary']
    assert result['analysis']['metrics']['advancers'] == 1
    assert result['analysis']['metrics']['equal_weight_return_pct'] == 0


def test_market_question_and_company_typo_are_routed(client):
    from backend.research import route_question
    selected, wants_news = route_question('why nvdia up', [{'Ticker': 'NVDA'}, {'Ticker': 'AAPL'}])
    assert selected == [{'Ticker': 'NVDA'}]
    assert wants_news
    answer = client.post('/ask', json={'question': 'how did the market do?'}).json()
    assert '1 of 2' in answer['answer']
    assert 'close $' not in answer['answer']


def test_question_with_wrong_direction_is_corrected(client):
    result = client.post('/ask', json={'question': 'Why did Microsoft rise?'}).json()
    assert 'MSFT fell on 2026-01-02' in result['premise_note']
    assert result['answer'].startswith(result['premise_note'])


def test_stock_news_always_searches_selected_company_and_displayed_date(client, monkeypatch):
    from backend import research
    calls = []
    def lookup(engine, ticker, market_date, question):
        calls.append((ticker, market_date, question))
        return {'status': 'no_results', 'articles': [], 'cache_hit': False}
    monkeypatch.setattr(research, 'get_news', lookup)
    result = client.post('/stock-news', json={'ticker': 'aapl', 'date': '2026-01-01'})
    assert result.status_code == 200
    payload = result.json()
    assert payload['ticker'] == 'AAPL'
    assert payload['date'] == '2026-01-01'
    assert payload['performance'][0]['Close'] == 100
    assert len(payload['performance']) == 1
    assert [(ticker, date) for ticker, date, _ in calls] == [('AAPL', '2026-01-01')]
    assert 'news_retrieval' in payload['tools_used']
    assert payload['news_status'] == 'no_results'


def test_stock_news_does_not_substitute_another_date_or_company(client, monkeypatch):
    from backend import research
    def forbidden(*args, **kwargs):
        raise AssertionError('Invalid selection should not consume news credits')
    monkeypatch.setattr(research, 'get_news', forbidden)
    assert client.post('/stock-news', json={'ticker': 'MSFT', 'date': '2026-01-01'}).status_code == 404
    assert client.post('/stock-news', json={'ticker': 'GOOG', 'date': '2026-01-02'}).status_code == 422
    assert client.post('/stock-news', json={'ticker': 'AAPL', 'date': 'invalid'}).status_code == 422


def test_stock_news_keeps_dated_links_when_commentary_fails(client, monkeypatch):
    from backend import research
    article = {'ticker': 'AAPL', 'title': 'Apple earnings', 'url': 'https://example.com/apple',
               'publisher': 'example.com', 'published_date': '2026-01-02T12:00:00Z',
               'content': 'Apple reported earnings.', 'relevance_score': .9}
    monkeypatch.setattr(research, 'get_news', lambda *args, **kwargs: {
        'status': 'ok', 'articles': [article], 'cache_hit': True})
    result = client.post('/stock-news', json={'ticker': 'AAPL', 'date': '2026-01-02'}).json()
    assert result['llm_source'] == 'fallback'
    assert result['news_status'] == 'ok'
    assert result['sources'][0]['url'] == article['url']
    assert result['sources'][0]['news_date'] == result['sources'][0]['stock_date'] == result['date']
    assert result['explanations'] == []


def test_technical_endpoint_and_dashboard(client):
    response=client.get('/technical/AAPL?start=2026-01-02&end=2026-01-02')
    assert response.status_code==200
    data=response.json()
    assert data['latest']['close']==104
    assert data['latest']['sma_200'] is None
    assert data['latest']['session_status']=='unknown'
    assert client.get('/technical/UNKNOWN').status_code==404
    assert client.get('/technical/AAPL?start=2026-02-01&end=2026-01-01').status_code==422
    assert client.get('/technical/AAPL?cutoff=2026-01-02T12:00:00').status_code==422
    assert client.get('/technical/AAPL?cutoff=2026-01-02T12:00:00Z').json()['latest'] is None
    html=client.get('/dashboard').text
    for element in ('technical-price','technical-volume','technical-rsi','technical-macd','technical-cutoff','technical-events'):
        assert f'id="{element}"' in html


def test_fundamental_api_periods_cutoff_and_offline(client,monkeypatch):
    from backend.financial_demo import seed
    from backend import financial_ingestion
    seed(main.engine)
    monkeypatch.setattr(financial_ingestion,'refresh_company',lambda *a,**k:pytest.fail('Read API must not refresh'))
    for period in ('annual','quarterly','ttm'):
        data=client.get(f'/fundamentals/DEMO?period={period}&limit=3').json()
        assert data['synthetic'] is True
        assert len(data['history'])==3
        assert data['metrics']['net_margin']['value']==20
        assert data['sources'] and all(r['synthetic'] and not r['source_url'] for r in data['sources'])
        assert data['metrics']['market_cap']['value'] is None
    cutoff=client.get('/fundamentals/DEMO?period=quarterly&cutoff=2025-05-01T12:00:00Z').json()
    assert cutoff['period_end']=='2025-03-31'
    assert all(r['available_at']<='2025-05-01T12:00:00Z' for r in cutoff['sources'])
    assert client.get('/financial-statements/DEMO?period=annual').json()['statements']
    assert len(client.get('/fundamentals/DEMO/history?limit=2').json()['history'])==2
    assert client.get('/fundamentals/UNKNOWN').status_code==404
    assert client.get('/fundamentals/AAPL').json()['status']=='unavailable'
    for ticker in ('SPY','QQQ'):
        assert client.get('/fundamentals/'+ticker).json()['status']=='not_applicable'
    for query in ('period=monthly','limit=41','currency=usd','cutoff=2025-01-01T12:00:00','cutoff=2999-01-01T00:00:00Z'):
        assert client.get('/fundamentals/DEMO?'+query).status_code==422
    from backend.models import FinancialRefresh
    from datetime import timezone
    with main.engine.begin() as c:
        c.execute(FinancialRefresh.__table__.update().values(last_success=datetime(2020,1,1,tzinfo=timezone.utc)))
    assert client.get('/fundamentals/DEMO').json()['status']=='stale'


def test_startup_refuses_unmigrated_and_incompatible_schema(monkeypatch):
    from backend.migrations.v001_baseline import Base as Old
    from backend.migrations import upgrade
    from sqlalchemy import text
    database=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
    monkeypatch.setattr(main,'engine',database)
    Old.metadata.create_all(database)
    with pytest.raises(RuntimeError,match='migrations'):
        with TestClient(main.app):pass
    upgrade(database)
    with TestClient(main.app) as client:
        assert client.get('/').status_code==200
    with database.begin() as c:c.execute(text('ALTER TABLE financial_companies ADD COLUMN unexpected TEXT'))
    with pytest.raises(RuntimeError,match='Incompatible'):
        with TestClient(main.app):pass


def test_ask_deterministic_financial_routes_never_refresh_providers(client, monkeypatch):
    from backend import technical, fundamentals, quantitative, research
    from backend.question_routing import intent
    monkeypatch.setattr(main.market_refresh,'ensure',lambda:pytest.fail('Unexpected Yahoo price refresh'))
    monkeypatch.setattr(main,'research',lambda *a,**k:pytest.fail('Unexpected news/LLM research'))
    monkeypatch.setattr(research,'get_news',lambda *a,**k:pytest.fail('Unexpected news provider'))
    monkeypatch.setattr(technical,'report',lambda engine,ticker:{'ticker':ticker,'status':'ok',
        'latest':{'date':'2026-01-02','session_status':'completed','observed_at':'2026-01-02T22:00:00Z',
                  'rsi_14':64.25,'close':250.,'sma_200':240.},'availability':{'stale':True},'methodology':technical.METHOD})
    for question,expected in [("What is Nvidia's RSI?",'64.250'),
                              ('Is Tesla above its 200-day moving average?','is above'),
                              ('What does MACD measure?','momentum'),
                              ('Explain what a high P/E ratio means.','does not by itself establish overvaluation')]:
        body=client.post('/ask',json={'question':question}).json()
        assert expected in body['answer']
        assert body['llm_source']=='rule' and body['news_status']=='not_requested'
    compared=client.post('/ask',json={'question':"Compare Apple and Microsoft's closing prices."}).json()
    assert '$104.00' in compared['answer'] and '$192.00' in compared['answer']
    assert compared['answer_kind']=='price' and compared['sources']==[]
    assert compared['price_context']['AAPL']['close']==104
    missing=client.post('/ask',json={'question':"What is Apple's trailing P/E ratio?"}).json()
    assert 'unavailable' in missing['answer'] and missing['answer_kind']=='fundamental'
    assert intent('Why did Microsoft decline?') is None
    assert intent('What news caused the stock movement?') is None


def test_ask_fundamental_values_match_engine_and_keep_provenance(client,monkeypatch):
    from backend.financial_demo import fixture
    from backend.financial_ingestion import persist
    from backend.fundamentals import report
    from backend.financial_data import digest
    from backend.models import FinancialCache
    from datetime import timezone
    now=datetime.now(timezone.utc)
    # Explicitly synthetic facts under monitored names only in this isolated test.
    for ticker in ('AAPL','MSFT'):
        company,filings,rows=fixture();company['ticker']=ticker
        for row in rows:row.update(ticker=ticker,id=digest([ticker,row['id']]))
        with main.engine.begin() as c:
            persist(c,company,filings,rows)
            c.execute(FinancialCache.__table__.insert().values(key=digest(['yahoo-current',ticker]),
                expires_at=now.timestamp()+3600,payload={'currency':'USD','regularMarketPrice':100,
                'sharesOutstanding':10000000,'regularMarketTime':now.timestamp(),'quote_utc':now.isoformat(),'provider':'yahoo-test'}))
    monkeypatch.setattr(main.market_refresh,'ensure',lambda:pytest.fail('Provider refresh'))
    monkeypatch.setattr(main,'research',lambda *a,**k:pytest.fail('Research should not run'))
    for question,ticker,key in [("What is Microsoft's free cash flow?",'MSFT','free_cash_flow'),
                               ("What is Apple's trailing P/E ratio?",'AAPL','trailing_pe')]:
        body=client.post('/ask',json={'question':question}).json()
        expected=report(main.engine,ticker,limit=1)
        assert body['financial_context'][ticker]['calculation']['value']==expected['metrics'][key]['value']
        assert body['financial_context'][ticker]['sources']
        if key=='trailing_pe' and expected['metrics'][key]['value'] is not None:
            assert expected['earnings_basis'] in body['answer'] and now.isoformat() in body['answer']
        assert '2025-12-31' in body['answer'] and 'SYNTHETIC' in body['answer']
    comparison=client.post('/ask',json={'question':"Compare Apple and Microsoft's revenue growth."}).json()
    assert set(comparison['financial_context'])=={'AAPL','MSFT'}
    assert all(c['metric']=='revenue_growth_yoy' for c in comparison['financial_context'].values())
    assert 'fiscal periods may differ' in comparison['answer']
    unsupported=client.post('/ask',json={'question':'Compare AAPL and GOOG revenue growth'}).json()
    assert 'Unsupported ticker(s): GOOG' in unsupported['answer']


def test_ask_lowest_beta_is_ranked_without_providers(client,monkeypatch):
    from backend import quantitative
    monkeypatch.setattr(main.market_refresh,'ensure',lambda:pytest.fail('Unexpected refresh'))
    monkeypatch.setattr(main,'research',lambda *a,**k:pytest.fail('Unexpected research'))
    monkeypatch.setattr(quantitative,'report',lambda *a,**k:{'as_of':'2026-01-02','window':60,'sessions':21,
        'benchmark':'SPY','stocks':[{'ticker':'AAPL','beta':1.2},{'ticker':'MSFT','beta':.7}]})
    body=client.post('/ask',json={'question':'Which monitored stock has the lowest beta?'}).json()
    assert 'MSFT beta: 0.700' in body['answer'] and 'AAPL beta:' not in body['answer']
    assert body['answer_kind']=='quantitative'


def test_ask_actual_technical_missing_and_price_comparison(client,monkeypatch):
    from backend.technical import report
    monkeypatch.setattr(main.market_refresh,'ensure',lambda:pytest.fail('Unexpected refresh'))
    monkeypatch.setattr(main,'research',lambda *a,**k:pytest.fail('Unexpected research'))
    body=client.post('/ask',json={'question':"What is Apple's RSI?"}).json()
    assert body['technical_context']['AAPL']['latest']['rsi_14']==report(main.engine,'AAPL')['latest']['rsi_14']
    assert 'unavailable' in body['answer']
    body=client.post('/ask',json={'question':"Compare Nvidia and Microsoft's closing prices."}).json()
    assert 'NVDA latest stored close: unavailable' in body['answer']
    assert 'MSFT latest stored close: $192.00' in body['answer']


def test_ask_multiple_metrics_share_reports_and_cutoff(client, monkeypatch):
    from backend import technical, fundamentals
    calls=[]
    def technical_report(engine,ticker,**kwargs):
        calls.append((ticker,kwargs))
        return {'latest':{'date':'2026-01-02','rsi_14':61.,'macd':2.5},
                'availability':{'stale':True},'status':'ok'}
    monkeypatch.setattr(technical,'report',technical_report)
    monkeypatch.setattr(main,'research',lambda *a,**k:pytest.fail('Unexpected research'))
    body=client.post('/ask',json={'question':"Apple RSI and MACD as of 2026-01-02"}).json()
    assert body['answer_kind']=='multi_metric'
    assert '61.000' in body['answer'] and '2.500' in body['answer']
    assert len(calls)==1 and calls[0][1]['cutoff'].isoformat().startswith('2026-01-03T04:59')
    assert len(body['components'])==2 and body['analysis_cutoff']
    calls.clear()
    def fundamental_report(engine,ticker,**kwargs):
        calls.append(kwargs)
        return {'status':'ok','period_end':'2025-12-31','metrics':{
            'revenue':{'value':100.,'unit':'USD'},'free_cash_flow':{'value':20.,'unit':'USD'}}}
    monkeypatch.setattr(fundamentals,'report',fundamental_report)
    body=client.post('/ask',json={'question':'Apple revenue and free cash flow',
        'cutoff':'2026-01-03T05:00:00Z','period':'annual'}).json()
    assert len(calls)==1 and calls[0]['period']=='annual' and calls[0]['cutoff']
    assert set(body['financial_context']['AAPL']['metrics'])=={'revenue','free_cash_flow'}


def test_ask_quantitative_multiple_metrics_week_and_cache(client,monkeypatch):
    from backend import quantitative
    calls=[]
    def report(engine,benchmark,sessions,window,**kwargs):
        calls.append((sessions,kwargs))
        return {'as_of':'2026-01-02','window':window,'sessions':sessions,'benchmark':benchmark,
                'stocks':[{'ticker':'AAPL','beta':1.2,'annualized_volatility_pct':25.}]}
    monkeypatch.setattr(quantitative,'report',report)
    body=client.post('/ask',json={'question':'Apple beta and volatility this week as of 2026-01-02'}).json()
    assert 'beta: 1.200' in body['answer'] and 'volatility (%): 25.000' in body['answer']
    assert len(calls)==1 and calls[0][0]==4  # Dec 29–Jan 2, excluding New Year's Day.
    assert str(calls[0][1]['as_of'])=='2026-01-02'


def test_ask_cutoff_validation_and_price_replay(client,monkeypatch):
    monkeypatch.setattr(main.market_refresh,'ensure',lambda:pytest.fail('Unexpected refresh'))
    for cutoff in ('2026-01-02T12:00:00','2999-01-02T12:00:00Z'):
        assert client.post('/ask',json={'question':'Apple closing price','cutoff':cutoff}).status_code==422
    body=client.post('/ask',json={'question':'Apple closing price as of 2025-12-31'}).json()
    assert 'unavailable' in body['answer']
    body=client.post('/ask',json={'question':'Apple closing price as of 2026-01-02'}).json()
    assert '$104.00' in body['answer'] and 'current stored revisions' in body['answer']
    body=client.post('/ask',json={'question':'Apple RSI as of 2026-02-30'}).json()
    assert 'valid past' in body['answer']


def test_ask_education_and_bounded_ambiguity_no_analysis(client,monkeypatch):
    from backend import technical, quantitative, fundamentals
    for module in (technical,quantitative,fundamentals):
        monkeypatch.setattr(module,'report',lambda *a,**k:pytest.fail('Unexpected calculation'))
    monkeypatch.setattr(main,'research',lambda *a,**k:pytest.fail('Unexpected research'))
    for question in ('Explain MACD','What is beta?','Define free cash flow','What does RSI and MACD measure?'):
        body=client.post('/ask',json={'question':question}).json()
        assert body['answer_kind']=='educational' and body['tools_used']==[]
    body=client.post('/ask',json={'question':'Apple SMA 20 and EMA 50'}).json()
    assert 'Specify a supported moving-average window' in body['answer']
    body=client.post('/ask',json={'question':'Apple RSI MACD ATR ADX OBV'}).json()
    assert 'at most four metrics' in body['answer']
    body=client.post('/ask',json={'question':'beta volatility sharpe drawdown correlation'}).json()
    assert 'at most four metrics' in body['answer']


def test_research_api_offline_and_simple_bypass(client,monkeypatch):
    monkeypatch.setattr(main.market_refresh,'ensure',lambda:pytest.fail('Unexpected refresh'))
    direct=client.post('/research/analyze',json={'question':'Apple closing price'})
    assert direct.status_code==200 and direct.json()['status']=='direct'
    assert direct.json()['usage']['llm_calls']==0
    research=client.post('/research/analyze',json={'question':'Analyze Apple momentum','cutoff':'2026-01-03T00:00:00Z'})
    assert research.status_code==200
    data=research.json()
    assert data['generation_mode']=='deterministic_fallback' and data['analysts']
    assert data['report']['sections']['technical']
    assert data['usage']['llm_calls']==data['usage']['news_calls']==0
    assert client.post('/research/analyze',json={'question':'Analyze Apple','domains':['shell']}).status_code==422


def test_research_api_live_requires_private_key(client,monkeypatch):
    monkeypatch.setenv('DATA_MODE','live')
    monkeypatch.setenv('RESEARCH_API_KEY','test-research-key')
    assert client.post('/research/analyze',json={'question':'Apple RSI'}).status_code==403
    response=client.post('/research/analyze',json={'question':'Apple closing price'},headers={'X-Research-Key':'test-research-key'})
    assert response.status_code==200 and response.json()['status']=='direct'


def test_research_sse_actual_events_and_private_resume(client,monkeypatch):
    import json
    response=client.post('/research/stream',json={'question':'Analyze Apple momentum'})
    assert response.status_code==200 and response.headers['content-type'].startswith('text/event-stream')
    events=[json.loads(line[6:]) for line in response.text.splitlines() if line.startswith('data: ')]
    assert events[0]['event']=='research_accepted'
    assert any(e.get('node')=='technical_evidence' and e['event']=='node_started' for e in events)
    assert any(e['event']=='validation_completed' for e in events)
    final=events[-1]
    assert final['event']=='research_completed'
    assert final['report']['research_id']==events[0]['research_id']
    assert final['report']['usage']['llm_calls']==final['report']['usage']['news_calls']==0
    assert all('report_state' not in e and 'request' not in e for e in events)
    monkeypatch.setenv('DEPLOYMENT_MODE','public_demo')
    assert client.post('/research/'+final['research_id']+'/resume/stream').status_code==403
    monkeypatch.setenv('DEPLOYMENT_MODE','local')
    monkeypatch.setenv('RESEARCH_API_KEY','private-test')
    assert client.post('/research/'+final['research_id']+'/resume').status_code==403
    assert client.post('/research/not-a-uuid/resume',headers={'X-Research-Key':'private-test'}).status_code==422
    monkeypatch.setenv('RESEARCH_CHECKPOINTS_ENABLED','true')
    assert client.post('/research/stream',json={'question':'What does P/E mean?'}).status_code==403


def test_valuation_api_and_comparison_provider_free(client):
    body=dict(method='fcff',currency='USD',valuation_date='2026-01-03T00:00:00Z',period_end='2025-12-31',
        starting_cash_flow=100.,horizon=5,growth_rates=[0.],discount_rate=.1,discount_rate_kind='wacc',terminal_growth=0.,
        shares_outstanding=10.,bridge=dict(cash=20.,debt=70.,nonoperating_assets=0.,other_claims=0.))
    response=client.post('/valuation/dcf',json=body)
    assert response.status_code==200 and response.json()['values']['value_per_share']==pytest.approx(95.)
    assert client.post('/valuation/dcf',json={**body,'discount_rate_kind':'cost_of_equity'}).status_code==422
    assert client.get('/valuation/AAPL/inputs?cutoff=2026-01-03T00:00:00Z').json()['fcff'] is None
    assert client.get('/valuation/UNKNOWN/inputs').status_code==422
    assert client.get('/valuation/AAPL/inputs?cutoff=2026-01-03').status_code==422
    result=client.post('/compare',json={'companies':['AAPL','MSFT'],'cutoff':'2026-01-03T00:00:00Z'})
    assert result.status_code==200
    assert [c['ticker'] for c in result.json()['companies']]==['AAPL','MSFT']
    assert not result.json()['periods_aligned']
    assert client.post('/compare',json={'companies':['AAPL','UNKNOWN']}).status_code==422


def test_delivery_preflight_is_stored_only(client,monkeypatch):
    monkeypatch.setenv('ALERT_EMAIL','allowed@example.invalid')
    monkeypatch.setattr(main.market_refresh,'ensure',lambda:pytest.fail('Unexpected refresh'))
    monkeypatch.setattr(main,'research',lambda *a,**kw:pytest.fail('Unexpected research'))
    check=client.get('/ai-summary/latest?eligibility_only=true')
    assert check.status_code==200 and 'signals' in check.json() and 'html' not in check.json()
    denied=client.post('/notifications/claim',json={'recipient':'wrong@example.invalid','date':'2026-01-02'})
    assert denied.status_code==403
