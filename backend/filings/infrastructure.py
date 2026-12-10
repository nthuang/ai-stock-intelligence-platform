"""Explicit transactionally versioned pgvector infrastructure, never startup DDL."""
import argparse
import os
import re
from sqlalchemy import text

VECTOR_VERSION = '0.8.2'
INFRA_VERSION = 1


def schema_name(value):
    if not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', value) or value in ('public', 'pg_catalog', 'information_schema'):
        raise ValueError('Use a dedicated filing schema')
    return value


def verify(connection, schema='financial_rag'):
    schema = schema_name(schema)
    if connection.dialect.name != 'postgresql':
        raise RuntimeError('Filing vector infrastructure requires PostgreSQL')
    version = connection.scalar(text("SELECT extversion FROM pg_extension WHERE extname='vector'"))
    namespace = connection.scalar(text("SELECT n.nspname FROM pg_extension e JOIN pg_namespace n ON n.oid=e.extnamespace WHERE e.extname='vector'"))
    if version != VECTOR_VERSION or namespace != 'public':
        raise RuntimeError('Pinned pgvector 0.8.2 in public schema required; run explicit setup')
    revision = connection.scalar(text(f'SELECT version FROM "{schema}".schema_revision'))
    # Revision 2 adds the explicitly migrated index; revision 1 remains a valid
    # extension-only installation. Index consumers perform their own v2 checks.
    if revision not in (INFRA_VERSION, 2):
        raise RuntimeError('Unsupported filing infrastructure revision')


def setup(engine, schema='financial_rag'):
    """All DDL rolls back on failure; reject unversioned feature schemas.

    Does not upgrade/downgrade another extension version or touch app migrations.
    Runtime roles need only usage/select, not permission to install extensions.
    """
    schema = schema_name(schema)
    if engine.dialect.name != 'postgresql':
        raise RuntimeError('Filing vector infrastructure requires PostgreSQL')
    from backend.migrations import require_current
    require_current(engine)
    with engine.begin() as connection:
        connection.execute(text("SET LOCAL lock_timeout='10s'"))
        connection.execute(text('SELECT pg_advisory_xact_lock(73190423)'))
        current = connection.scalar(text('SELECT current_schema()'))
        if current == schema:
            raise ValueError('Filing schema must differ from application schema')
        existing = connection.scalar(text('SELECT oid FROM pg_namespace WHERE nspname=:name'), {'name': schema})
        if existing:
            verify(connection, schema)
            return INFRA_VERSION
        available = connection.scalar(text("SELECT count(*) FROM pg_available_extension_versions WHERE name='vector' AND version=:version"), {'version': VECTOR_VERSION})
        if not available:
            raise RuntimeError('Pinned pgvector binaries unavailable; use the documented extension-enabled image')
        installed = connection.scalar(text("SELECT extversion FROM pg_extension WHERE extname='vector'"))
        if installed and installed != VECTOR_VERSION:
            raise RuntimeError('Existing vector extension differs; explicit operator migration required')
        connection.execute(text(f"CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public VERSION '{VECTOR_VERSION}'"))
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        connection.execute(text(f'CREATE TABLE "{schema}".schema_revision (version integer PRIMARY KEY CHECK (version=1))'))
        connection.execute(text(f'INSERT INTO "{schema}".schema_revision VALUES (1)'))
        verify(connection, schema)
    return INFRA_VERSION


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database-url-env', required=True, help='Name of operator-selected database URL environment variable')
    parser.add_argument('--schema', default=os.getenv('FILING_INDEX_SCHEMA','financial_rag'))
    parser.add_argument('--apply', action='store_true', help='Explicitly install the pinned extension and feature revision')
    args = parser.parse_args()
    from sqlalchemy import create_engine
    url = os.environ.get(args.database_url_env)
    if not url:
        parser.error('Selected database URL environment variable is unset')
    engine = create_engine(url)
    try:
        if args.apply:
            setup(engine, args.schema)
        else:
            with engine.connect() as connection:
                verify(connection, args.schema)
        print('Pinned financial RAG infrastructure verified')
    finally:
        engine.dispose()


if __name__ == '__main__':
    main()
