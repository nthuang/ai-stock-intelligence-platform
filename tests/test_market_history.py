from datetime import timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine

from backend import technical, quantitative, screening
from backend.agents import cache, validation
from backend.agents.state import ResearchRequest, ToolResult
from backend.market_calendar import year_schedule
from backend.market_history import derive, eligible, policy
from backend.models import Base, StockPrice, StockObservation


@pytest.fixture
def history():
    engine = create_engine('sqlite://')
    Base.metadata.create_all(engine)
    calendar = year_schedule(2025).iloc[:80]
    cutoff = calendar.market_close.iloc[-1].to_pydatetime()
    with engine.begin() as c:
        for ticker in ('AAPL', 'SPY'):
            for i, (day, bar) in enumerate(calendar.iterrows()):
                v = 100. + i
                c.execute(StockPrice.__table__.insert().values(
                    ticker=ticker, date=day, open=v, high=v+1, low=v-1, close=v,
                    volume=100., ma_7=-999, daily_return_pct=-999))
                if i == 72 and ticker == 'AAPL':
                    continue
                stamp = bar.market_close
                if (ticker, i) in [('AAPL', 74), ('SPY', 78)]:
                    stamp = cutoff + timedelta(seconds=1)
                c.execute(StockObservation.__table__.insert().values(
                    ticker=ticker, date=day, observed_at=stamp))
    yield engine, cutoff
    engine.dispose()


def test_strict_before_indicators_and_patterns(history):
    engine, cutoff = history
    revised = technical.report(engine, 'AAPL', cutoff=cutoff)
    strict = technical.report(engine, 'AAPL', cutoff=cutoff, market_mode='strict')
    assert strict['latest']['close'] == 179
    for key in ('macd', 'rsi_14', 'sma_20', 'historical_volatility_pct'):
        assert revised['latest'][key] is not None
        assert strict['latest'][key] is None
    assert strict['series'][74]['close'] is None and strict['series'][72]['close'] is None
    assert all(p['confirmable_date'] <= cutoff.date().isoformat() for p in strict['analysis']['pivots'])
    assert not technical.report(engine, 'AAPL', cutoff=cutoff-timedelta(days=200),
                                market_mode='strict')['latest']


def test_strict_risk_and_screens(history):
    engine, cutoff = history
    def risk(mode):
        report = quantitative.report(engine, as_of=cutoff.date(), market_mode=mode, cutoff=cutoff)
        return next(r for r in report['stocks'] if r['ticker']=='AAPL')
    for field in ('beta', 'annualized_volatility_pct', 'cumulative_return_pct', 'max_drawdown_pct'):
        assert risk('retrospective')[field] is not None
        assert risk('strict')[field] is None
    spec = dict(universe='custom', tickers=['AAPL'], cutoff=cutoff, columns=['technical.rsi_14','risk.beta'])
    a = screening.search(engine, spec)
    b = screening.search(engine, dict(spec, market_mode='strict'))
    assert a['snapshot_id'] != b['snapshot_id']
    assert all(v['value'] is None for v in b['rows'][0]['values'].values())


def test_rebuild_and_provisional(history):
    engine, cutoff = history
    with engine.connect() as c:
        rows = [dict(r) for r in c.execute(StockPrice.__table__.select().where(
            StockPrice.ticker=='AAPL').order_by(StockPrice.date)).mappings()]
    assert derive(rows)[-1]['ma_7'] == 176
    assert eligible([dict(rows[-1], observed_at=cutoff-timedelta(seconds=1))], 'strict', cutoff) == []


def test_market_evidence_and_cache_identity(history):
    _, cutoff = history
    def identities(mode):
        data = dict(market_policy=policy(mode, cutoff), stocks=[dict(ticker='AAPL',beta=1.)])
        result = ToolResult(name='risk_metrics',domain='risk',status='ok',data={'comparison':data})
        ev, = validation.evidence_for([result])
        req = ResearchRequest(question='Compare Apple risk', market_mode=mode, cutoff=cutoff)
        state = SimpleNamespace(request=req, filing_snapshot=None, results=[result], analysis_cutoff=cutoff)
        return ev.id, cache.key_for(state)
    assert all(x != y for x, y in zip(identities('strict'), identities('retrospective')))


def test_hidden_benchmark_and_sentiment_overlay(history):
    from backend.sentiment.service import price_context
    engine, cutoff = history
    # The extra second admits both previously late records, but never the missing one.
    bounds = dict(tickers=['AAPL'], start=cutoff-timedelta(days=30), cutoff=cutoff)
    revised = price_context(engine, **bounds)['AAPL']
    strict = price_context(engine, **bounds, market_mode='strict')['AAPL']
    assert len(revised) == len(strict)+2
    bounds['cutoff'] += timedelta(seconds=1)
    assert len(price_context(engine, **bounds, market_mode='strict')['AAPL']) == len(strict)+1
    report = quantitative.report(engine, window=4, cutoff=cutoff, market_mode='strict')
    row = next(r for r in report['stocks'] if r['ticker']=='AAPL')
    assert row['annualized_volatility_pct'] is not None and row['beta'] is None
    later = quantitative.report(engine, window=4, cutoff=bounds['cutoff'], market_mode='strict')
    assert next(r for r in later['stocks'] if r['ticker']=='AAPL')['beta'] is not None
