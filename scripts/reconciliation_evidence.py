"""Read-only evidence format for the isolated SEC-only reconciliation proposal."""
import hashlib
import io
import json

from psycopg2 import sql

ORDER = (
    'public.financial_companies', 'public.financial_filings', 'public.financial_observations',
    'sec_corpus.sec_documents', 'sec_corpus.sec_document_sections',
    'sec_corpus.sec_document_chunks', 'financial_rag.embedding_model_versions',
    'financial_rag.sec_chunk_embeddings', 'financial_rag.sec_chunk_lexical',
    'financial_rag.corpus_versions', 'financial_rag.corpus_members',
)


def origin(table):
    schema, name = table.split('.')
    return (schema if schema == 'public' else schema + '_v3') + '.' + name


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identity(cur):
    cur.execute("""SELECT current_database(),d.oid,system_identifier::text,
                   current_setting('port'),inet_server_addr()::text,current_setting('data_directory')
                   FROM pg_database d,pg_control_system() WHERE d.datname=current_database()""")
    return list(cur.fetchone())


def setup(cur):
    for setting in ("TimeZone='UTC'", "DateStyle='ISO, YMD'", "extra_float_digits=3",
                    "bytea_output='hex'", "search_path=pg_catalog,public", "row_security=off"):
        cur.execute('SET LOCAL ' + setting)


def tables(cur):
    cur.execute("""SELECT schemaname||'.'||tablename FROM pg_tables
                   WHERE schemaname NOT IN ('pg_catalog','information_schema') ORDER BY 1""")
    return [r[0] for r in cur.fetchall()]


def identifier(name):
    return sql.Identifier(*name.split('.'))


def read_table(cur, name):
    cur.execute("""SELECT attname,format_type(atttypid,atttypmod),attnotnull,
                   attidentity,attgenerated FROM pg_attribute WHERE attrelid=%s::regclass
                   AND attnum>0 AND NOT attisdropped ORDER BY attnum""", (name,))
    columns = cur.fetchall()
    if not columns:
        raise ValueError('Missing table')
    buf = io.BytesIO()
    cur.copy_expert(sql.SQL('COPY {} TO STDOUT').format(identifier(name)), buf)
    rows = buf.getvalue().split(b'\n')[:-1]
    hashes = sorted(digest(r) for r in rows)
    return {'columns': digest(json.dumps(columns).encode()), 'count': len(rows),
            'rows': digest(''.join(hashes).encode())}, buf


def snapshot(cur, names):
    return {name: read_table(cur, name)[0] for name in names}


def market_class(private, pilot):
    """OHLCV equality only. A matching price never authorizes a timestamp change."""
    if private is None:
        return 'pilot_only'
    if pilot is None:
        return 'private_only'
    keys = ('open', 'high', 'low', 'close', 'volume')
    if any(private[k] is None or pilot[k] is None for k in keys):
        return 'incomplete'
    return 'same_ohlcv' if all(private[k] == pilot[k] for k in keys) else 'conflict'
