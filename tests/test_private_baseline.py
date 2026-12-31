"""Opt-in tests. Set BASELINE_TEST_URL only for a disposable six-table PG17 restore."""
import os
from contextlib import contextmanager

import pytest
from sqlalchemy import create_engine, event, inspect, text

from scripts.prepare_private_baseline import ADDITIONS, LEGACY, prepare


@pytest.fixture
def target():
    if not os.getenv('BASELINE_TEST_URL'):
        pytest.skip('Requires dedicated PG17 restore')
    engine = create_engine(os.environ['BASELINE_TEST_URL'])
    with engine.connect() as c:
        row = c.execute(text("""
            SELECT current_database(), system_identifier, oid FROM pg_control_system(),
            pg_database WHERE datname=current_database()
        """)).one()
        assert row[0] == 'baseline_preflight'
        assert set(inspect(c).get_table_names()) == LEGACY
        c.rollback()
        outer = c.begin()

        class Sandbox:
            dialect = c.dialect

            @contextmanager
            def begin(self):
                with c.begin_nested():
                    yield c

        try:
            yield c, Sandbox(), dict(database=row[0], system_id=row[1], database_oid=row[2])
        finally:
            outer.rollback()
    engine.dispose()


@pytest.mark.parametrize('change', [
    'CREATE TABLE unexpected (id integer)',
    'CREATE TABLE watchlist (id integer)',
    'ALTER TABLE news_cache ALTER COLUMN payload DROP NOT NULL',
    'ALTER TABLE stock_prices ENABLE ROW LEVEL SECURITY',
    'ALTER SEQUENCE stock_prices_id_seq INCREMENT BY 2',
    'CREATE INDEX unexpected_index ON news_usage (searches)',
    'CREATE SCHEMA other',
])
def test_reject_drift(target, change):
    c, engine, guard = target
    c.exec_driver_sql(change)
    with pytest.raises(RuntimeError):
        prepare(engine, **guard)
    assert 'price_history_state' not in inspect(c).get_table_names()


def test_identity_guard(target):
    c, engine, guard = target
    guard['database_oid'] += 1
    with pytest.raises(RuntimeError, match='target'):
        prepare(engine, **guard)
    assert set(inspect(c).get_table_names()) == LEGACY


def test_second_create_failure_rolls_back_first(target):
    c, engine, guard = target

    @event.listens_for(c, 'before_cursor_execute')
    def fail(conn, cursor, statement, parameters, context, many):
        if 'CREATE TABLE price_history_state' in statement:
            raise RuntimeError('injected failure')

    with pytest.raises(RuntimeError, match='injected failure'):
        prepare(engine, **guard)
    assert set(inspect(c).get_table_names()) == LEGACY


def test_idempotent(target):
    c, engine, guard = target
    assert prepare(engine, **guard) == ADDITIONS
    assert prepare(engine, **guard) == ()
    for table in ADDITIONS:
        assert c.scalar(text('SELECT count(*) FROM public.' + table)) == 0
