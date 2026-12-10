"""Explicit v1 immutable filing corpus in a dedicated PostgreSQL schema.

Corpus storage is independent of the optional pgvector extension. This allows
ingestion and exact-source inspection without installing a model or extension.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json
from sqlalchemy import (MetaData, Table, Column, String, Text, Integer, DateTime,
    LargeBinary, Boolean, ForeignKey, UniqueConstraint, Index, text, inspect, select)
from backend.filings.infrastructure import schema_name
from backend.filings.parsing import parse_html, chunk_document, digest

CORPUS_REVISION = 1


def tables(connection, schema='sec_corpus'):
    schema = schema_name(schema)
    app_schema = connection.scalar(text('SELECT current_schema()'))
    if app_schema == schema:
        raise ValueError('Corpus schema must differ from the application schema')
    metadata = MetaData(schema=schema)
    # Reference existing identities; these two stubs are NEVER created here.
    Table('financial_companies', metadata, Column('ticker', String(12), primary_key=True), schema=app_schema)
    Table('financial_filings', metadata, Column('id', String(64), primary_key=True), schema=app_schema)
    documents = Table('sec_documents', metadata,
        Column('id', String(64), primary_key=True),
        Column('filing_id', String(64), ForeignKey(f'{app_schema}.financial_filings.id'), nullable=False),
        Column('ticker', String(12), ForeignKey(f'{app_schema}.financial_companies.ticker'), nullable=False),
        Column('cik', String(10), nullable=False), Column('accession', String(24), nullable=False),
        Column('form', String(12), nullable=False), Column('accepted_at', DateTime(timezone=True)),
        Column('source_url', String(512), nullable=False), Column('retrieved_at', DateTime(timezone=True), nullable=False),
        Column('raw_html', LargeBinary, nullable=False), Column('raw_hash', String(64), nullable=False),
        Column('source_text', Text, nullable=False), Column('source_hash', String(64), nullable=False),
        Column('parser_version', String(64), nullable=False), Column('limitations', Text, nullable=False),
        Column('amends_filing_id', String(64), ForeignKey(f'{app_schema}.financial_filings.id')),
        UniqueConstraint('filing_id','raw_hash','parser_version', name='uq_document_source_version'),
        Index('ix_document_scope','ticker','accepted_at','form'))
    sections = Table('sec_document_sections', metadata,
        Column('id', String(64), primary_key=True),
        Column('document_id', String(64), ForeignKey(documents.c.id), nullable=False),
        Column('heading', Text), Column('parent_id', String(64), ForeignKey(f'{schema}.sec_document_sections.id')), Column('item', String(12)),
        Column('start_offset', Integer, nullable=False), Column('end_offset', Integer, nullable=False),
        Column('ambiguous', Boolean, nullable=False))
    chunks = Table('sec_document_chunks', metadata,
        Column('id', String(64), primary_key=True),
        Column('document_id', String(64), ForeignKey(documents.c.id), nullable=False),
        Column('section_id', String(64), ForeignKey(sections.c.id), nullable=False),
        Column('start_offset', Integer, nullable=False), Column('end_offset', Integer, nullable=False),
        Column('original_text', Text, nullable=False), Column('normalized_text', Text, nullable=False),
        Column('token_count', Integer, nullable=False), Column('content_hash', String(64), nullable=False),
        Column('chunking_version', String(96), nullable=False), Column('tokenizer_version', String(96), nullable=False),
        Index('ix_chunk_document','document_id'))
    jobs = Table('sec_document_ingestion', metadata,
        Column('filing_id', String(64), ForeignKey(f'{app_schema}.financial_filings.id'), primary_key=True),
        Column('status', String(24), nullable=False), Column('attempts', Integer, nullable=False),
        Column('updated_at', DateTime(timezone=True), nullable=False), Column('next_attempt', DateTime(timezone=True), nullable=False),
        Column('document_id', String(64), ForeignKey(documents.c.id)), Column('error', String(160)))
    revisions = Table('schema_revision', metadata, Column('version', Integer, primary_key=True),
        Column('applied_at', DateTime(timezone=True), nullable=False))
    return {table.name: table for table in (documents, sections, chunks, jobs, revisions)}


def verify(connection, schema='sec_corpus'):
    expected = tables(connection, schema)
    return verify_tables(connection, expected, schema, CORPUS_REVISION)


def verify_tables(connection, expected, schema, revision):
    """Validate a frozen additive feature revision without search-path guesses."""
    inspector = inspect(connection)
    if set(inspector.get_table_names(schema=schema)) != set(expected):
        raise RuntimeError('Unknown or incomplete filing corpus schema')
    for name, table in expected.items():
        actual = {column['name']: column for column in inspector.get_columns(name, schema=schema)}
        if set(actual) != set(table.c.keys()):
            raise RuntimeError('Incompatible filing corpus columns')
        for column in table.c:
            found = actual[column.name]
            if (found['type']._type_affinity != column.type._type_affinity or
                found['nullable'] != column.nullable or
                any(getattr(found['type'], key, None) != getattr(column.type, key, None)
                    for key in ('length','timezone','dimension'))):
                raise RuntimeError('Incompatible filing corpus column type')
        if set(inspector.get_pk_constraint(name, schema=schema)['constrained_columns']) != {c.name for c in table.primary_key}:
            raise RuntimeError('Incompatible filing corpus primary key')
        # Catalog identities avoid pg_get_constraintdef hiding schemas on the
        # search_path (SQLAlchemy's ignore_search_path guesses the local schema).
        foreign_rows = connection.execute(text('''
            SELECT ARRAY(SELECT a.attname FROM unnest(c.conkey) WITH ORDINALITY k(num,ord)
                JOIN pg_attribute a ON a.attrelid=c.conrelid AND a.attnum=k.num ORDER BY k.ord) AS local_columns,
                rn.nspname AS remote_schema, rt.relname AS remote_table,
                ARRAY(SELECT a.attname FROM unnest(c.confkey) WITH ORDINALITY k(num,ord)
                JOIN pg_attribute a ON a.attrelid=c.confrelid AND a.attnum=k.num ORDER BY k.ord) AS remote_columns
            FROM pg_constraint c JOIN pg_class t ON t.oid=c.conrelid
            JOIN pg_namespace n ON n.oid=t.relnamespace JOIN pg_class rt ON rt.oid=c.confrelid
            JOIN pg_namespace rn ON rn.oid=rt.relnamespace
            WHERE c.contype='f' AND n.nspname=:schema AND t.relname=:table
        '''), {'schema':schema,'table':name}).mappings()
        actual_foreign = {(tuple(fk['local_columns']), fk['remote_schema'], fk['remote_table'], tuple(fk['remote_columns']))
                          for fk in foreign_rows}
        expected_foreign = {(tuple(fk.column_keys), next(iter(fk.elements)).column.table.schema,
                             next(iter(fk.elements)).column.table.name, tuple(element.column.name for element in fk.elements))
                            for fk in table.foreign_key_constraints}
        if actual_foreign != expected_foreign:
            raise RuntimeError('Incompatible filing corpus foreign keys')
        actual_unique = {tuple(item['column_names']) for item in inspector.get_unique_constraints(name, schema=schema)}
        expected_unique = {tuple(c.name for c in item.columns) for item in table.constraints if isinstance(item, UniqueConstraint)}
        actual_indexes = {(item['name'], tuple(item['column_names']), item['unique']) for item in inspector.get_indexes(name, schema=schema)
                          if not item.get('duplicates_constraint')}
        expected_indexes = {(item.name, tuple(c.name for c in item.columns), item.unique) for item in table.indexes}
        if actual_unique != expected_unique or actual_indexes != expected_indexes or inspector.get_check_constraints(name, schema=schema):
            raise RuntimeError('Incompatible filing corpus constraints')
    if connection.execute(select(expected['schema_revision'].c.version)).scalars().all() != [revision]:
        raise RuntimeError('Unsupported filing corpus revision')
    return expected


def setup(engine, schema='sec_corpus'):
    if engine.dialect.name != 'postgresql':
        raise RuntimeError('Filing corpus storage requires PostgreSQL')
    from backend.migrations import require_current
    require_current(engine)
    schema = schema_name(schema)
    with engine.begin() as connection:
        connection.execute(text("SET LOCAL lock_timeout='10s'"))
        connection.execute(text('SELECT pg_advisory_xact_lock(73190424)'))
        if connection.scalar(text('SELECT oid FROM pg_namespace WHERE nspname=:schema'), {'schema': schema}):
            verify(connection, schema)
            return CORPUS_REVISION
        expected = tables(connection, schema)
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        for table in expected.values():
            table.create(connection)
        connection.execute(expected['schema_revision'].insert().values(version=CORPUS_REVISION, applied_at=datetime.now(timezone.utc)))
        verify(connection, schema)
    return CORPUS_REVISION


def store_document(connection, filing, company, raw, tokenizer, *, retrieved_at, source_url, schema='sec_corpus', amends_filing_id=None):
    """Append a source version and chunks atomically in the caller transaction."""
    from sqlalchemy.dialects.postgresql import insert
    from backend.filings.parsing import verify_excerpt
    from backend.filings.ingestion import primary_url
    import re
    if filing['ticker'] != company['ticker'] or filing['form'] not in {'10-K','10-Q','10-K/A','10-Q/A'}:
        raise ValueError('Filing/company scope mismatch')
    filename = source_url.rsplit('/', 1)[-1]
    if primary_url(company['cik'], filing['accession'], filename) != source_url:
        raise ValueError('Source URL does not match filing identity')
    if filing['accepted_at'] is not None and filing['accepted_at'].tzinfo is None:
        raise ValueError('Aware acceptance timestamp required')
    expected = tables(connection, schema)
    document = parse_html(raw)
    identifier = digest(filing['id'], document.raw_hash, document.parser_version)
    parsed_chunks = chunk_document(document, filing['id'], company['ticker'], tokenizer)
    if not parsed_chunks:
        raise ValueError('No eligible prose chunks; raw source not admitted as indexed prose')
    existing = connection.execute(select(expected['sec_documents']).where(expected['sec_documents'].c.id == identifier)).mappings().first()
    if existing and (existing['raw_html'] != raw or existing['source_text'] != document.source_text or existing['source_hash'] != document.source_hash):
        raise ValueError('Immutable filing source hash conflict')
    values = dict(id=identifier, filing_id=filing['id'], ticker=company['ticker'], cik=company['cik'],
        accession=filing['accession'], form=filing['form'], accepted_at=filing['accepted_at'],
        source_url=source_url, retrieved_at=retrieved_at, raw_html=raw, raw_hash=document.raw_hash,
        source_text=document.source_text, source_hash=document.source_hash, parser_version=document.parser_version,
        limitations=json.dumps(document.limitations), amends_filing_id=amends_filing_id)
    connection.execute(insert(expected['sec_documents']).values(**values).on_conflict_do_nothing(index_elements=['id']))
    section_ids = {section.id: digest(identifier, section.id) for section in document.sections}
    for section in document.sections:
        connection.execute(insert(expected['sec_document_sections']).values(id=section_ids[section.id], document_id=identifier,
            heading=section.heading, parent_id=section_ids.get(section.parent_id), item=section.item,
            start_offset=section.start, end_offset=section.end, ambiguous=section.ambiguous).on_conflict_do_nothing(index_elements=['id']))
    for chunk in parsed_chunks:
        verify_excerpt(document, chunk)
        connection.execute(insert(expected['sec_document_chunks']).values(id=chunk.id, document_id=identifier,
            section_id=section_ids[chunk.section_id], start_offset=chunk.start, end_offset=chunk.end,
            original_text=chunk.original_text, normalized_text=chunk.normalized_text, token_count=chunk.token_count,
            content_hash=chunk.content_hash, chunking_version=chunk.chunking_version,
            tokenizer_version=chunk.tokenizer_version).on_conflict_do_nothing(index_elements=['id']))
    return identifier, len(parsed_chunks)


def corpus_version(connection, schema='sec_corpus'):
    """Content identity; includes all processing methodologies and immutable versions."""
    expected = tables(connection, schema)
    documents, chunks = expected['sec_documents'], expected['sec_document_chunks']
    rows = connection.execute(select(documents.c.id, documents.c.source_hash, documents.c.parser_version,
        chunks.c.id, chunks.c.chunking_version, chunks.c.tokenizer_version).join(chunks, chunks.c.document_id == documents.c.id)
        .order_by(documents.c.id, chunks.c.id)).all()
    return digest(CORPUS_REVISION, [list(row) for row in rows])


def main():
    import argparse
    import os
    from sqlalchemy import create_engine
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database-url-env', required=True)
    parser.add_argument('--schema', default=os.getenv('FILING_CORPUS_SCHEMA','sec_corpus'))
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if not os.environ.get(args.database_url_env):
        parser.error('Selected database URL environment variable is unset')
    engine = create_engine(os.environ[args.database_url_env])
    try:
        if args.apply:
            setup(engine, args.schema)
        else:
            with engine.connect() as connection:
                verify(connection, args.schema)
        print('Filing corpus revision 1 verified')
    finally:
        engine.dispose()


if __name__ == '__main__':
    main()
