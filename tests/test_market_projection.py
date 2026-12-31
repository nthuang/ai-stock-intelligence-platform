import os
from datetime import datetime

import psycopg2
import pytest

from scripts.market_projection import known_by, project, rehearse_fixture

BASE = dict(ticker='FIX', date='2026-04-24 00:00:00', open=11., high=12., low=10.,
            close=11., volume=15., observed_at=None)
NEW = dict(BASE, date='2026-04-27 00:00:00', observed_at='2026-04-28 01:00:00+00:00')


@pytest.mark.parametrize('change', [
    dict(volume=-1), dict(open=float('nan')), dict(volume=0.5), dict(ticker='REAL'),
    dict(observed_at=None), dict(observed_at='2026-04-27 18:00:00+00:00'),
    dict(date='2026-04-26 00:00:00'), dict(date=BASE['date']), dict(signal='buy'),
])
def test_block(change):
    with pytest.raises(ValueError):
        project([BASE], [dict(NEW, **change)], {'FIX'})


def test_cutoff():
    rows = project([BASE], [NEW], {'FIX'})
    assert known_by(rows, datetime.fromisoformat('2026-04-27 22:00:00+00:00')) == []
    assert known_by(rows, datetime.fromisoformat(NEW['observed_at'])) == [NEW]
    with pytest.raises(ValueError):
        project([BASE], [NEW, NEW], {'FIX'})


@pytest.mark.skipif(not os.getenv('MARKET_FIXTURE_SOCKET'), reason='Requires isolated regression cluster')
def test_transaction():
    conn = psycopg2.connect(host=os.environ['MARKET_FIXTURE_SOCKET'], dbname='regression')
    try:
        conn.set_session(isolation_level='SERIALIZABLE')
        with conn, conn.cursor() as c:
            c.execute("SELECT current_database(), current_setting('data_directory'), inet_server_addr()")
            assert c.fetchone() == ('regression', '/work/sectest', None)
            c.execute("""CREATE TEMP TABLE stock_prices(ticker text,date text,open float8,high float8,
                         low float8,close float8,volume float8,PRIMARY KEY(ticker,date))""")
            c.execute("""CREATE TEMP TABLE stock_observations(ticker text,date text,observed_at text,
                         PRIMARY KEY(ticker,date), FOREIGN KEY(ticker,date) REFERENCES pg_temp.stock_prices)""")
            c.execute("INSERT INTO pg_temp.stock_prices VALUES ('FIX','2026-04-24 00:00:00',11,12,10,11,15)")
        assert rehearse_fixture(conn, [BASE], [NEW]) == 1
        conn.rollback()
        with conn:
            assert rehearse_fixture(conn, [BASE], [NEW]) == 1
        with conn:
            assert rehearse_fixture(conn, [BASE], [NEW]) == 0
        with pytest.raises(ValueError, match='drift'), conn:
            rehearse_fixture(conn, [BASE], [dict(NEW, volume=25.)])
    finally:
        conn.close()
