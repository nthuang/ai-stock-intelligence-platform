from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, select

from backend.models import FinancialBudget, FinancialCache
from scripts import snapshot_pilot as pilot

STAMP = datetime(2026, 12, 19, 12, tzinfo=timezone.utc)
QUOTE = dict(symbol='AAPL', currency='USD', exchange='NMS', exchangeTimezoneName='America/New_York',
             quoteType='EQUITY', regularMarketPrice=10, sharesOutstanding=100, marketCap=1000,
             regularMarketTime=datetime(2026, 12, 18, 21, tzinfo=timezone.utc).timestamp())


@pytest.fixture
def db(monkeypatch):
    monkeypatch.setattr(pilot, 'now', lambda: STAMP)
    engine = create_engine('sqlite://')
    for model in (FinancialBudget, FinancialCache):
        model.__table__.create(engine)
    with engine.connect() as c:
        yield c


class Offline:
    def __init__(self, c, status=200):
        self.c, self.status, self.calls = c, status, []

    def get(self, url, *, params, allow_redirects, timeout):
        self.calls.append(url)
        assert pilot.count(self.c, pilot.HTTP) == len(self.calls)
        assert not allow_redirects and timeout == 10
        if not params:
            return SimpleNamespace(status_code=404 if url == pilot.URLS['cookie'] else 200, text='fake')
        assert params == {'symbols': pilot.SYMBOLS[len(self.calls)-3], 'crumb': 'fake'}
        if self.status == 0:
            raise TimeoutError()
        return SimpleNamespace(status_code=self.status, json=lambda: {
            'quoteResponse': {'result': [dict(QUOTE, symbol=params['symbols'])]}})


def test_fixed_transport_and_one_shot(db):
    s = Offline(db)
    audit = dict(attempts=[], profiles=[])
    pilot.collect(db, s, audit)
    assert s.calls == [pilot.URLS[k] for k in ('cookie','crumb','quote','quote','quote')]
    assert pilot.count(db, 'yahoo:2026-12-19') == pilot.count(db, pilot.LOGICAL) == 3
    assert 'fake' not in str(audit)
    assert len(db.scalars(select(FinancialCache.payload)).all()) == 3
    with pytest.raises(RuntimeError, match='already used'):
        pilot.collect(db, s, audit)
    assert len(s.calls) == 5


@pytest.mark.parametrize('status', [0, 301, 401, 403, 429, 500])
def test_failure_charged_no_repeat(db, status):
    session = Offline(db, status)
    with pytest.raises((RuntimeError, TimeoutError)):
        pilot.collect(db, session, dict(attempts=[], profiles=[]))
    db.rollback()
    assert pilot.count(db, pilot.HTTP) == len(session.calls) == 3
    assert pilot.count(db, pilot.LOGICAL) == 1
    assert not db.scalar(select(FinancialCache.payload))


def test_limits(db):
    for key, limit in ((pilot.HTTP, 15), (pilot.LOGICAL, 3), ('yahoo:2026-12-19', 20)):
        for _ in range(limit):
            pilot.reserve(db, {key: limit})
        with pytest.raises(RuntimeError):
            pilot.reserve(db, {key: limit})
        assert pilot.count(db, key) == limit


@pytest.mark.parametrize('changes', [dict(symbol='MSFT'),dict(currency='EUR'),dict(quoteType='ETF'),
    dict(sharesOutstanding=None, weightedAverageSharesDiluted=100),dict(marketCap=900),
    dict(regularMarketTime=STAMP.timestamp()+1),dict(regularMarketTime=QUOTE['regularMarketTime']-864000),
    dict(regularMarketPrice=float('nan')),dict(sharesOutstanding=0)])
def test_reject_incompatible_fields(changes):
    with pytest.raises(ValueError):
        pilot.validate(dict(QUOTE, **changes), 'AAPL', STAMP)
