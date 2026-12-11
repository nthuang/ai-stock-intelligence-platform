"""Verify a running demo over HTTP, without calling a paid summary provider."""
import argparse
import json
from urllib.request import Request, urlopen


def check(base_url: str) -> None:
    def get(path):
        with urlopen(base_url.rstrip('/') + path, timeout=10) as response:
            assert response.status == 200
            return json.load(response)

    health = get('/health')
    if health.get('public_dataset')=='fictional-public-v1':
        assert set(get('/tickers')['tickers'])=={'DEMO','DEMOL','EDUCO'}
        assert {r['ticker'] for r in get('/benchmarks')['benchmarks']}=={'DEMO_BENCH','EDU_BENCH'}
        assert get('/analytics')['benchmark_status']=='ok'
        assert get('/technical/DEMO')['latest']['sma_200'] is not None
        assert get('/fundamentals/EDUCO?period=annual')['synthetic'] is True
        assert all(r['Ticker'] in {'DEMO','DEMOL','EDUCO'} for r in get('/stocks?limit=1000'))
        print('Fictional public HTTP smoke passed: independent companies, benchmarks, warm indicators, financials, no real ticker observations')
        return
    if health['mode'] == 'demo':
        financial = get('/fundamentals/DEMO?period=annual&limit=4')
        assert financial['synthetic'] is True
        assert financial['metrics']['net_margin']['value'] == 20
        assert len(financial['history']) == 4
        assert get('/fundamentals/AAPL')['status'] == 'unavailable'
        assert get('/fundamentals/SPY')['status'] == 'not_applicable'
        assert get('/financial-statements/DEMO?period=quarterly')['statements']

    status = get('/system/status')
    assert status['market']['exchange'] == 'NASDAQ'
    assert 'remaining' in status['news_budget_utc']['daily']
    assert status['health']['latest_date'] == health['latest_date']
    assert health['rows'] >= 620
    assert len(get('/tickers')['tickers']) == 5
    assert len(get('/watchlist')['stocks']) == 5
    benchmarks = get('/benchmarks')['benchmarks']
    assert {row['ticker'] for row in benchmarks} == {'SPY', 'QQQ'}
    analytics = get('/analytics?benchmark=SPY&sessions=21&window=60')
    assert analytics['benchmark_status'] == 'ok'
    assert len(analytics['stocks']) == 5
    assert all(row['beta'] is not None for row in analytics['stocks'])
    assert all(row['Ticker'] not in {'SPY', 'QQQ'} for row in get('/signals/latest'))
    technical = get('/technical/AAPL')
    assert technical['status'] == 'ok'
    assert technical['latest']['rsi_14'] is not None
    assert technical['latest']['sma_200'] is None  # unchanged short demo fixture
    assert technical['latest']['session_status'] == 'unknown'
    assert technical['methodology']['formulas']['macd']
    assert len(technical['series']) >= 100
    assert len(get('/latest')) == 5
    rows = get('/stocks?ticker=AAPL&limit=2')
    assert len(rows) == 2 and all(row['Ticker'] == 'AAPL' for row in rows)
    assert get('/stocks?limit=1&offset=1') != get('/stocks?limit=1')
    warmup = get('/stocks?ticker=AAPL&start=2025-10-27&end=2025-10-27')
    assert warmup[0]['MA_30'] is None
    assert 'StockRecord' in get('/openapi.json')['components']['schemas']
    with urlopen(base_url.rstrip('/') + '/dashboard', timeout=10) as response:
        assert b'Market Observatory' in response.read()
    request = Request(base_url.rstrip('/') + '/ask',
                      data=json.dumps({'question': "What is AAPL's closing price?"}).encode(),
                      headers={'Content-Type': 'application/json'})
    with urlopen(request, timeout=10) as response:
        answer = json.load(response)
    assert answer['news_status'] == 'not_requested' and answer['sources'] == []
    # Only generate summaries when external calls are guaranteed disabled.
    if health['mode'] == 'demo':
        summary = get('/ai-summary/latest')
        assert summary['llm_source'] != 'groq' and summary['sources'] == []
        assert len(summary['performance']) == 5
    if health['mode'] == 'demo':
        request = Request(base_url.rstrip('/') + '/research/analyze',
            data=json.dumps({'question':'Analyze DEMO profitability and technical momentum',
                             'companies':['DEMO'],'period':'annual'}).encode(),
            headers={'Content-Type':'application/json'})
        with urlopen(request, timeout=30) as response:
            research=json.load(response)
        assert research['generation_mode']=='deterministic_fallback'
        assert research['usage']['llm_calls']==research['usage']['news_calls']==0
        assert research['status']=='partial' and research['report']['sections']['fundamental']
    print('Demo smoke checks passed: ingestion, pagination, nulls, schemas, dashboard, research, system status')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://localhost:8000')
    check(parser.parse_args().base_url)
