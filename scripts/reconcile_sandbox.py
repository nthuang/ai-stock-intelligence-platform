"""Offline SEC-only transfer to a new sandbox. Authenticated plaintext on stdin.

No application defaults or .env loading. Require a separately approved digest
and target identity. Do not use a production endpoint or the comparison copy.
"""
import argparse
import json
import os
import sys

import psycopg2
from psycopg2 import sql

from scripts.reconciliation_evidence import (
    ORDER, digest, identifier, identity, origin, read_table, setup, snapshot, tables,
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def references(cur, source):
    # Logical joins beyond native foreign keys. COPY enforces the latter too.
    corpus = 'sec_corpus_v3' if source else 'sec_corpus'
    rag = 'financial_rag_v3' if source else 'financial_rag'
    cur.execute(f"""
        SELECT EXISTS (
          SELECT FROM public.financial_filings f LEFT JOIN public.financial_companies c
            USING(ticker) WHERE c.ticker IS NULL
          UNION ALL SELECT FROM public.financial_observations o LEFT JOIN
            public.financial_filings f USING(ticker,accession)
            WHERE f.id IS NULL OR o.available_at IS NULL OR o.available_at < o.accepted_at
          UNION ALL SELECT FROM {corpus}.sec_documents d LEFT JOIN public.financial_filings f
            ON f.id=d.filing_id AND f.accession=d.accession AND f.ticker=d.ticker WHERE f.id IS NULL
          UNION ALL SELECT FROM {corpus}.sec_document_sections s
            LEFT JOIN {corpus}.sec_documents d ON d.id=s.document_id
            LEFT JOIN {corpus}.sec_document_sections p ON p.id=s.parent_id AND p.document_id=s.document_id
            WHERE d.id IS NULL OR (s.parent_id IS NOT NULL AND p.id IS NULL)
          UNION ALL SELECT FROM {corpus}.sec_document_chunks c
            LEFT JOIN {corpus}.sec_document_sections s ON c.section_id=s.id AND s.document_id=c.document_id
            LEFT JOIN {rag}.sec_chunk_lexical l ON c.id=l.chunk_id
            LEFT JOIN {rag}.sec_chunk_embeddings e ON c.id=e.chunk_id AND c.content_hash=e.content_hash
            WHERE s.id IS NULL OR e.chunk_id IS NULL OR l.chunk_id IS NULL
          UNION ALL SELECT FROM {rag}.corpus_versions v
            LEFT JOIN {rag}.embedding_model_versions m ON m.id=v.model_id
            WHERE m.id IS NULL OR v.complete IS NOT TRUE
          UNION ALL SELECT FROM {rag}.corpus_members m
            LEFT JOIN {rag}.corpus_versions v ON v.id=m.corpus_id
            LEFT JOIN {rag}.sec_chunk_embeddings e ON e.chunk_id=m.chunk_id AND e.model_id=v.model_id
            WHERE e.chunk_id IS NULL
        )
    """)
    require(not cur.fetchone()[0], 'Broken dependency or availability')


def reconcile(source, target, raw, approved_digest, target_oid, *, apply=False):
    require(digest(raw) == approved_digest, 'Unapproved manifest')
    plan = json.loads(raw)
    require(plan['version'] == 1 and tuple(plan['order']) == ORDER, 'Unexpected plan')
    before, after = plan['before'], plan['after']
    require(before.keys() == after.keys() and
            {k for k in after if before[k] != after[k]} == set(ORDER), 'Invalid scope')
    require(all(before[k]['count'] == 0 for k in ORDER), 'Expected empty feature tables')
    source.set_session(readonly=True, isolation_level='REPEATABLE READ')
    target.set_session(readonly=not apply, isolation_level='SERIALIZABLE')
    with source, target, source.cursor() as src, target.cursor() as dst:
        setup(src)
        setup(dst)
        require(identity(src) == plan['source'], 'Wrong source')
        actual = identity(dst)
        # Compare the approved restore by fingerprint, keeping its local name private.
        expected = ('c1d640125e5df6691f776bf93385d4667d37bb25f672d94df70dfee8c97272bf'
                    if plan['source'][0] == 'pilot_compare' else digest(b'reconcile_sandbox'))
        require(digest(actual[0].encode()) == expected
                and actual[1:] == [target_oid, *plan['target'][2:]]
                and actual[4] is None and target_oid not in (plan['target'][1], plan['source'][1]),
                'Wrong sandbox')
        require(set(tables(dst)) == set(before), 'Unexpected tables')
        if apply:
            dst.execute("SET LOCAL lock_timeout = '5s'")
            dst.execute("SELECT pg_advisory_xact_lock(73190422)")
            dst.execute(sql.SQL('LOCK TABLE {} IN SHARE ROW EXCLUSIVE MODE NOWAIT').format(
                sql.SQL(',').join(map(identifier, sorted(before)))))
        dst.execute("""SELECT EXISTS (SELECT FROM pg_trigger WHERE NOT tgisinternal)
                       OR EXISTS (SELECT FROM pg_constraint WHERE NOT convalidated)
                       OR EXISTS (SELECT FROM pg_index WHERE NOT indisvalid)
                       OR current_setting('session_replication_role') <> 'origin'""")
        require(not dst.fetchone()[0], 'Unsafe target constraints or triggers')
        current = snapshot(dst, before)
        require(current == before or current == after, 'Target drift or partial application')
        references(src, True)
        count = 0
        for name in ORDER:
            summary, buf = read_table(src, origin(name))
            require(summary == after[name] and summary['columns'] == before[name]['columns'],
                    'Source or schema drift')
            require(sorted(digest(r) for r in buf.getvalue().split(b'\n')[:-1])
                    == plan['sorted_records'][name], 'Record mismatch')
            if current == before:
                count += summary['count']
                if apply:
                    buf.seek(0)
                    dst.copy_expert(sql.SQL('COPY {} FROM STDIN').format(identifier(name)), buf)
        if apply or current == after:
            if apply:
                dst.execute('SET CONSTRAINTS ALL IMMEDIATE')
            references(dst, False)
            require(snapshot(dst, before) == after, 'Postcondition failed')
        return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--approved-sha256', required=True)
    parser.add_argument('--sandbox-oid', type=int, required=True)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    try:
        from contextlib import closing
        with closing(psycopg2.connect(os.environ['RECON_SOURCE'])) as src, \
                closing(psycopg2.connect(os.environ['RECON_SANDBOX'])) as dst:
            count = reconcile(src, dst, sys.stdin.buffer.read(), args.approved_sha256,
                              args.sandbox_oid, apply=args.apply)
    except Exception:
        raise SystemExit('Reconciliation failed. Verify database state before retrying.') from None
    print('Inserted' if args.apply else 'Would insert', count)


if __name__ == '__main__':
    main()
