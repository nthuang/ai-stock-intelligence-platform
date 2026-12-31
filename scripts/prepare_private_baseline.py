"""Explicit PostgreSQL 17 preparation for the observed unversioned stock-review schema.

Run only on a separately approved restored target with writers frozen. This step
precedes backend.migrations. It never creates a revision ledger or seeds rows.
"""
import argparse
import hashlib
import json
import os

from sqlalchemy import MetaData, create_engine, inspect, text

from backend.migrations import Baseline, verify

LEGACY = frozenset({
    'stock_prices', 'stock_observations', 'news_cache',
    'news_usage', 'research_cache', 'alert_deliveries',
})
ADDITIONS = ('watchlist', 'price_history_state')
SIGNATURES = {
    6: 'a2e053cbac3356ab6eff6464fb6dd238669292322701ca5c65098f1a4155a8f6',
    8: 'f7cd4f3b9ac0d05638bdaac64adeee224b1a25fd9071d01f78a58271ffbb6f64',
}

# Compare catalog definitions without local OIDs, statistics or role names.
# Include details that SQLAlchemy reflection can normalize or omit.
DEFINITIONS = """
SELECT c.relname, c.relkind, c.relpersistence, c.relrowsecurity, c.relforcerowsecurity,
       c.relispartition, c.reloptions, c.relreplident, am.amname,
       (SELECT jsonb_agg(jsonb_build_array(a.attname, format_type(a.atttypid,a.atttypmod),
               a.attnotnull,a.attidentity,a.attgenerated,a.attisdropped,
               a.attcollation::regcollation::text,pg_get_expr(d.adbin,d.adrelid))
               ORDER BY a.attnum)
          FROM pg_attribute a LEFT JOIN pg_attrdef d
            ON (a.attrelid,a.attnum)=(d.adrelid,d.adnum)
         WHERE a.attrelid=c.oid AND a.attnum>0),
       (SELECT jsonb_agg(jsonb_build_array(conname,pg_get_constraintdef(oid),convalidated)
                         ORDER BY conname COLLATE "C")
          FROM pg_constraint WHERE conrelid=c.oid),
       (SELECT pg_get_indexdef(indexrelid) FROM pg_index WHERE indexrelid=c.oid
          AND indisvalid AND indisready AND indislive),
       (SELECT jsonb_build_array(seqtypid::regtype::text,seqstart,seqincrement,
                 seqmax,seqmin,seqcache,seqcycle) FROM pg_sequence WHERE seqrelid=c.oid),
       EXISTS(SELECT FROM pg_trigger WHERE tgrelid=c.oid),
       EXISTS(SELECT FROM pg_rewrite WHERE ev_class=c.oid),
       EXISTS(SELECT FROM pg_policy WHERE polrelid=c.oid),
       EXISTS(SELECT FROM pg_inherits WHERE inhparent=c.oid OR inhrelid=c.oid)
FROM pg_class c LEFT JOIN pg_am am ON am.oid=c.relam
WHERE c.relnamespace='public'::regnamespace ORDER BY c.relname COLLATE "C"
"""


def signature(connection):
    rows = connection.exec_driver_sql(DEFINITIONS).all()
    payload = json.dumps([list(row) for row in rows], sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()


def validate(connection, names):
    if signature(connection) != SIGNATURES[len(names)]:
        raise RuntimeError('Unsupported public schema definitions')
    metadata = MetaData()
    for name in names:
        Baseline.metadata.tables[name].to_metadata(metadata)
    verify(connection, metadata)
    if connection.scalar(text("SELECT pg_get_serial_sequence('public.stock_prices','id')")) != 'public.stock_prices_id_seq':
        raise RuntimeError('Unexpected price sequence ownership')


def prepare(engine, *, database, system_id, database_oid):
    """Return the names created. Any check failure rolls back both additions."""
    if engine.dialect.name != 'postgresql':
        raise RuntimeError('PostgreSQL required')
    with engine.begin() as c:
        c.exec_driver_sql("SET LOCAL search_path = pg_catalog, public")
        row = c.exec_driver_sql("""
            SELECT current_database(), system_identifier, d.oid,
                   current_setting('server_version_num')::int / 10000
            FROM pg_control_system(), pg_database d WHERE datname=current_database()
        """).one()
        if tuple(row) != (database, system_id, database_oid, 17):
            raise RuntimeError('Unexpected PostgreSQL target')
        if c.scalar(text("""
            SELECT EXISTS (SELECT FROM pg_event_trigger WHERE evtenabled <> 'D')
                OR EXISTS (SELECT FROM pg_proc WHERE pronamespace='public'::regnamespace)
                OR EXISTS (SELECT FROM pg_namespace WHERE nspname NOT IN
                    ('public','information_schema') AND nspname !~ '^pg_')
                OR EXISTS (SELECT FROM pg_extension WHERE extname <> 'plpgsql')
        """)):
            raise RuntimeError('Unexpected schemas, extensions or executable objects')
        c.exec_driver_sql("SET LOCAL lock_timeout = '5s'")
        c.exec_driver_sql('SELECT pg_advisory_xact_lock(73190422)')
        c.exec_driver_sql("SET LOCAL search_path = public")
        if c.scalar(text("SELECT current_schema()")) != 'public':
            raise RuntimeError('Missing public schema')
        names = set(inspect(c).get_table_names(schema='public'))
        complete = LEGACY.union(ADDITIONS)
        if names not in (LEGACY, complete):
            raise RuntimeError('Expected exactly six legacy or eight unversioned baseline tables')
        c.exec_driver_sql('LOCK TABLE ' + ', '.join('public.' + t for t in sorted(names))
                          + ' IN ACCESS EXCLUSIVE MODE NOWAIT')
        validate(c, names)
        if names == complete:
            return ()
        for name in ADDITIONS:
            Baseline.metadata.tables[name].create(c)
        validate(c, complete)
        return ADDITIONS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True)
    parser.add_argument('--system-id', required=True, type=int)
    parser.add_argument('--database-oid', required=True, type=int)
    args = parser.parse_args()
    engine = create_engine(os.environ['BASELINE_TARGET_URL'])
    try:
        created = prepare(engine, **vars(args))
        print('Created watchlist and price_history_state' if created else 'Baseline already prepared')
    finally:
        engine.dispose()


if __name__ == '__main__':
    main()
