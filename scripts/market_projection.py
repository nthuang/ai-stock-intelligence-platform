"""Offline market projection. No persistent apply path."""
import math
from datetime import datetime

from backend.market_calendar import session_bounds

FIELDS = ('ticker', 'date', 'open', 'high', 'low', 'close', 'volume', 'observed_at')


def session(row):
    return row['ticker'], row['date']


def project(originals, additions, allowed):
    """Retain the entire private side, including unknown observation times."""
    merged = {session(row): row for row in originals}
    if len(merged) != len(originals):
        raise ValueError('Duplicate baseline')
    for row in additions:
        symbol, day = session(row)
        if set(row) != set(FIELDS) or symbol not in allowed or (symbol, day) in merged:
            raise ValueError('Unexpected payload, identity or overlap')
        bounds = session_bounds(day[:10])
        if not bounds or day[10:] != ' 00:00:00' or not row['observed_at']:
            raise ValueError('Invalid session or unknown availability')
        stamp = datetime.fromisoformat(row['observed_at'])
        if not stamp.tzinfo or stamp < bounds[1]:
            raise ValueError('Unconfirmed close')
        if not (0 < row['low'] <= min(row['open'], row['close'])
                <= max(row['open'], row['close']) <= row['high'] < math.inf
                and all(math.isfinite(row[k]) for k in FIELDS[2:7])
                and row['volume'] >= 0 and float(row['volume']).is_integer()):
            raise ValueError('Invalid OHLCV')
        merged[symbol, day] = row
    return [merged[k] for k in sorted(merged)]


def known_by(rows, cutoff):
    """Strict observed-time view, distinct from revised session history."""
    return [r for r in rows if r['observed_at']
            and datetime.fromisoformat(r['observed_at']) <= cutoff
            and session_bounds(r['date'][:10])[1] <= cutoff]


def rehearse_fixture(conn, originals, additions):
    """Synthetic PostgreSQL only. Caller owns commit or rollback."""
    after = project(originals, additions, {'FIX'})
    if any(r['ticker'] != 'FIX' for r in originals):
        raise ValueError('Fixture only')
    with conn.cursor() as cur:
        cur.execute("SELECT current_database(), current_setting('data_directory'), inet_server_addr()")
        if cur.fetchone() != ('regression', '/work/sectest', None):
            raise ValueError('Wrong fixture database')
        cur.execute('LOCK TABLE pg_temp.stock_prices, pg_temp.stock_observations IN EXCLUSIVE MODE NOWAIT')

        def read():
            cur.execute("""SELECT ticker, date, open, high, low, close, volume, observed_at
                           FROM pg_temp.stock_prices FULL JOIN pg_temp.stock_observations
                           USING (ticker,date) ORDER BY ticker,date""")
            return [dict(zip(FIELDS, row)) for row in cur.fetchall()]

        current = read()
        if current == after:
            return 0
        if current != sorted(originals, key=session):
            raise ValueError('Baseline drift')
        cur.executemany("""INSERT INTO pg_temp.stock_prices
                           (ticker,date,open,high,low,close,volume)
                           VALUES (%(ticker)s,%(date)s,%(open)s,%(high)s,%(low)s,%(close)s,%(volume)s)""", additions)
        cur.executemany("""INSERT INTO pg_temp.stock_observations (ticker,date,observed_at)
                           VALUES (%(ticker)s,%(date)s,%(observed_at)s)""", additions)
        if read() != after:
            raise ValueError('Projection mismatch')
        return len(additions)
