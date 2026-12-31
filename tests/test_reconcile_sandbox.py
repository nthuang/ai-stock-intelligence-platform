"""Synthetic tests only. Integration requires two explicitly empty scratch databases."""
import json
import os
from contextlib import closing

import psycopg2
import pytest
from psycopg2 import sql

from scripts.reconciliation_evidence import (
    ORDER, digest, identifier, identity, market_class, origin, read_table, setup, snapshot,
)
from scripts.reconcile_sandbox import reconcile


def test_price_dispositions():
    price = dict(open=1, high=2, low=1, close=1.5, volume=100, observed_at=None)
    assert market_class(price, dict(price, observed_at='later')) == 'same_ohlcv'
    assert price['observed_at'] is None
    assert market_class(price, dict(price, high=2.000000000000001)) == 'conflict'
    assert market_class(price, dict(price, volume=101)) == 'conflict'
    assert market_class(price, None) == 'private_only'
    assert market_class(None, price) == 'pilot_only'
    assert market_class(price, dict(price, volume=None)) == 'incomplete'


def test_refuse_bad_digest_before_connecting():
    with pytest.raises(ValueError, match='Unapproved'):
        reconcile(None, None, b'{}', 'wrong', 0, apply=True)


# One fictional row per dependency plus a private-state sentinel.
ROWS = [
    ('ticker text primary key', "'TEST'"),
    ('id int, ticker text, accession text', "1,'TEST','accession'"),
    ('ticker text, accession text, available_at int, accepted_at int', "'TEST','accession',5,4"),
    ('id int, filing_id int, ticker text, accession text', "1,1,'TEST','accession'"),
    ('id int, document_id int, parent_id int', '1,1,NULL'),
    ('id int, section_id int, document_id int, content_hash text', "1,1,1,'content'"),
    ('id int', '1'),
    ('chunk_id int, model_id int, content_hash text', "1,1,'content'"),
    ('chunk_id int', '1'),
    ('id int, model_id int, complete boolean', '1,1,true'),
    ('corpus_id int, chunk_id int', '1,1'),
]


@pytest.mark.skipif(not os.getenv('RECON_FIXTURE_SOCKET'), reason='Requires empty synthetic PG databases')
def test_sandbox_transaction():
    def connect(db):
        return psycopg2.connect(host=os.environ['RECON_FIXTURE_SOCKET'], dbname=db)

    names = list(ORDER) + ['public.news_usage']
    with closing(connect('reconcile_fixture')) as src, closing(connect('reconcile_sandbox')) as dst:
        for db, source in [(src, True), (dst, False)]:
            with db, db.cursor() as c:
                c.execute("SELECT count(*) FROM pg_tables WHERE schemaname='public'")
                if c.fetchone()[0]:
                    # A previously interrupted run may have committed only fixture setup.
                    c.execute('SELECT amount FROM public.news_usage')
                    assert c.fetchall() == [(42 if source else 9,)]
                    c.execute('SELECT ticker FROM public.financial_companies')
                    assert c.fetchall() == ([('TEST',)] if source else [])
                    continue
                for schema in ['sec_corpus', 'financial_rag']:
                    c.execute(sql.SQL('CREATE SCHEMA {}').format(
                        sql.Identifier(schema + ('_v3' if source else ''))))
                for name, (cols, vals) in zip(ORDER, ROWS, strict=True):
                    table = identifier(origin(name) if source else name)
                    c.execute(sql.SQL('CREATE TABLE {} (' + cols + ')').format(table))
                    if source:
                        c.execute(sql.SQL('INSERT INTO {} VALUES (' + vals + ')').format(table))
                c.execute('CREATE TABLE public.news_usage (amount int)')
                c.execute('INSERT INTO public.news_usage VALUES (%s)', (42 if source else 9,))

        with src, dst, src.cursor() as s, dst.cursor() as d:
            setup(s)
            setup(d)
            before = snapshot(d, names)
            after = before.copy()
            hashes = {}
            for name in ORDER:
                after[name], buf = read_table(s, origin(name))
                hashes[name] = [digest(buf.getvalue()[:-1])]
            target = identity(d)
            oid = target[1]
            target[1] = 0
            target[0] = 'fictional_reference'
            plan = dict(version=1, source=identity(s), target=target, before=before,
                        after=after, order=ORDER, sorted_records=hashes)

        def run(apply=True, expected=oid):
            raw = json.dumps(plan).encode()
            return reconcile(src, dst, raw, digest(raw), expected, apply=apply)

        with pytest.raises(ValueError, match='Wrong sandbox'):
            run(expected=oid+1)
        assert run(False) == len(ORDER)
        last = hashes[ORDER[-1]]
        hashes[ORDER[-1]] = ['drift']
        with pytest.raises(ValueError, match='Record mismatch'):
            run()
        hashes[ORDER[-1]] = last
        with dst, dst.cursor() as c:
            setup(c)
            assert snapshot(c, names) == before
        assert run() == len(ORDER)
        assert run() == run(False) == 0
        with dst, dst.cursor() as c:
            setup(c)
            assert snapshot(c, names) == after
        before['public.news_usage']['rows'] = 'unexpected'
        with pytest.raises(ValueError, match='Target drift'):
            run()
