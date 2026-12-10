"""Explicit immutable corpus snapshots, FTS indexes and incremental vector batches."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from sqlalchemy import (MetaData, Table, Column, String, Text, Integer, DateTime, Boolean,
    ForeignKey, Index, select, text, func)
from sqlalchemy.dialects.postgresql import TSVECTOR, insert
from sqlalchemy.types import UserDefinedType
from backend.filings import storage, infrastructure
from backend.filings.parsing import digest

INDEX_REVISION = 2
RETRIEVAL_VERSION = 'exact-cosine-english-fts-or-rrf-v2'


class Vector(UserDefinedType):
    cache_ok = True
    def __init__(self, dimension=384):
        self.dimension = int(dimension)
    def get_col_spec(self, **kwargs):
        return f'public.vector({self.dimension})'


def tables(connection, schema='financial_rag', corpus_schema='sec_corpus'):
    from sqlalchemy.dialects.postgresql.base import ischema_names
    ischema_names['vector'] = Vector
    ischema_names['public.vector'] = Vector
    schema, corpus_schema = infrastructure.schema_name(schema), infrastructure.schema_name(corpus_schema)
    metadata = MetaData(schema=schema)
    chunk_ref = Table('sec_document_chunks', metadata, Column('id',String(64),primary_key=True), schema=corpus_schema)
    models = Table('embedding_model_versions',metadata,Column('id',String(64),primary_key=True),
        Column('manifest',Text,nullable=False),Column('dimension',Integer,nullable=False))
    embeddings = Table('sec_chunk_embeddings',metadata,
        Column('chunk_id',String(64),ForeignKey(chunk_ref.c.id),primary_key=True),
        Column('model_id',String(64),ForeignKey(models.c.id),primary_key=True),
        Column('content_hash',String(64),nullable=False),Column('embedding',Vector(),nullable=False),
        Column('created_at',DateTime(timezone=True),nullable=False))
    lexical = Table('sec_chunk_lexical',metadata,Column('chunk_id',String(64),ForeignKey(chunk_ref.c.id),primary_key=True),
        Column('search_text',TSVECTOR,nullable=False),Index('ix_filing_search_gin','search_text',postgresql_using='gin'))
    corpora = Table('corpus_versions',metadata,Column('id',String(64),primary_key=True),
        Column('source_version',String(64),nullable=False),Column('model_id',String(64),ForeignKey(models.c.id),nullable=False),
        Column('retrieval_version',String(64),nullable=False),Column('complete',Boolean,nullable=False),
        Column('created_at',DateTime(timezone=True),nullable=False))
    members = Table('corpus_members',metadata,
        Column('corpus_id',String(64),ForeignKey(corpora.c.id),primary_key=True),
        Column('chunk_id',String(64),ForeignKey(chunk_ref.c.id),primary_key=True))
    revision = Table('schema_revision',metadata,Column('version',Integer,primary_key=True))
    return {table.name:table for table in (models,embeddings,lexical,corpora,members,revision)}


def verify(connection, schema='financial_rag', corpus_schema='sec_corpus'):
    infrastructure.verify(connection,schema)
    expected = tables(connection,schema,corpus_schema)
    return storage.verify_tables(connection,expected,schema,INDEX_REVISION)


def setup(engine, schema='financial_rag', corpus_schema='sec_corpus'):
    infrastructure.setup(engine,schema)
    with engine.begin() as connection:
        connection.execute(text("SET LOCAL lock_timeout='10s'"))
        connection.execute(text('SELECT pg_advisory_xact_lock(73190423)'))
        storage.verify(connection,corpus_schema)
        expected = tables(connection,schema,corpus_schema)
        revision = connection.scalar(select(expected['schema_revision'].c.version))
        if revision == 1:
            for name,table in expected.items():
                if name != 'schema_revision':
                    table.create(connection)
            connection.execute(text(f'ALTER TABLE "{schema}".schema_revision DROP CONSTRAINT schema_revision_version_check'))
            connection.execute(expected['schema_revision'].update().values(version=INDEX_REVISION))
        verify(connection,schema,corpus_schema)
    return INDEX_REVISION


def vector_literal(vector):
    if len(vector) != 384 or any(not isinstance(value,(int,float)) or not math.isfinite(value) for value in vector):
        raise ValueError('Expected a finite 384-dimensional embedding')
    norm = math.sqrt(sum(float(value)**2 for value in vector))
    if not .999 <= norm <= 1.001:
        raise ValueError('Expected an L2-normalized embedding')
    return '['+','.join(format(float(value),'.9g') for value in vector)+']'


def index_corpus(engine, embedder, *, max_chunks=2000, schema='financial_rag', corpus_schema='sec_corpus'):
    """Resumable append-only embedding generation. No calls from research/startup.

    Each completed batch commits independently. A failed batch leaves an incomplete
    snapshot, never eligible for retrieval. Retrying reuses prior model/chunk vectors.
    Source versions are rechecked before publishing the completed snapshot.
    """
    if not 1 <= max_chunks <= 10000:
        raise ValueError('Index bound must be 1–10000 chunks')
    if embedder.dimension != 384:
        raise ValueError('Embedding dimension differs from storage methodology')
    manifest = json.dumps(embedder.manifest,sort_keys=True)
    if sha256(manifest.encode()).hexdigest() != embedder.version:
        raise ValueError('Embedding manifest/version mismatch')
    from backend.news_cache import exclusive
    with exclusive(engine,'financial-filing-index') as connection:
        if connection is None:
            return {'status':'busy'}
        expected = verify(connection,schema,corpus_schema)
        chunks = storage.tables(connection,corpus_schema)['sec_document_chunks']
        rows = connection.execute(select(chunks).order_by(chunks.c.id).limit(max_chunks+1)).mappings().all()
        if len(rows) > max_chunks:
            raise ValueError('Corpus exceeds explicit indexing bound; increase --max-chunks after review')
        if not rows:
            return {'status':'unavailable','reason':'No stored chunks'}
        source_version = storage.corpus_version(connection,corpus_schema)
        identifier = digest(source_version,embedder.version,RETRIEVAL_VERSION)
        models,embeddings,lexical,corpora,members = (expected[name] for name in (
            'embedding_model_versions','sec_chunk_embeddings','sec_chunk_lexical','corpus_versions','corpus_members'))
        connection.execute(insert(models).values(id=embedder.version,manifest=manifest,dimension=384).on_conflict_do_nothing())
        if connection.scalar(select(models.c.manifest).where(models.c.id==embedder.version)) != manifest:
            raise ValueError('Immutable model manifest conflict')
        connection.execute(insert(corpora).values(id=identifier,source_version=source_version,model_id=embedder.version,
            retrieval_version=RETRIEVAL_VERSION,complete=False,created_at=datetime.now(timezone.utc)).on_conflict_do_nothing())
        for row in rows:
            connection.execute(insert(members).values(corpus_id=identifier,chunk_id=row['id']).on_conflict_do_nothing())
            statement = insert(lexical).values(chunk_id=row['id'],search_text=func.to_tsvector('english',row['normalized_text']))
            connection.execute(statement.on_conflict_do_nothing())
        connection.commit()
        existing = dict(connection.execute(select(embeddings.c.chunk_id,embeddings.c.content_hash)
            .where(embeddings.c.model_id==embedder.version,embeddings.c.chunk_id.in_([row['id'] for row in rows]))).all())
        if any(row['id'] in existing and existing[row['id']] != row['content_hash'] for row in rows):
            raise ValueError('Immutable embedding/source hash conflict')
        pending = [row for row in rows if row['id'] not in existing]
        generated = 0
        for offset in range(0,len(pending),32):
            batch = pending[offset:offset+32]
            vectors = embedder.encode([row['original_text'] for row in batch])
            if len(vectors) != len(batch):
                raise ValueError('Embedding batch count mismatch')
            # Validate entire batch before its first insert.
            literals = [vector_literal(vector) for vector in vectors]
            for row,literal in zip(batch,literals):
                connection.execute(text(f'''INSERT INTO "{schema}".sec_chunk_embeddings
                    (chunk_id,model_id,content_hash,embedding,created_at)
                    VALUES (:chunk,:model,:hash,CAST(:vector AS public.vector),:now)
                    ON CONFLICT (chunk_id,model_id) DO NOTHING'''),
                    {'chunk':row['id'],'model':embedder.version,'hash':row['content_hash'],'vector':literal,'now':datetime.now(timezone.utc)})
            connection.commit()
            generated += len(batch)
        if storage.corpus_version(connection,corpus_schema) != source_version:
            return {'status':'partial','reason':'Corpus changed during indexing; retry against a new snapshot','corpus_version':identifier}
        connection.execute(corpora.update().where(corpora.c.id==identifier).values(complete=True))
        connection.commit()
        return {'status':'ok','corpus_version':identifier,'source_version':source_version,
            'model_version':embedder.version,'chunks':len(rows),'new_embeddings':generated}


def main():
    import argparse
    import os
    from sqlalchemy import create_engine
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database-url-env',required=True)
    parser.add_argument('--schema',default=os.getenv('FILING_INDEX_SCHEMA','financial_rag'))
    parser.add_argument('--corpus-schema',default=os.getenv('FILING_CORPUS_SCHEMA','sec_corpus'))
    parser.add_argument('--setup',action='store_true')
    parser.add_argument('--model-directory',default=os.getenv('FILING_MODEL_DIRECTORY'))
    parser.add_argument('--max-chunks',type=int,default=2000)
    args = parser.parse_args()
    if not os.environ.get(args.database_url_env):
        parser.error('Selected database URL environment variable is unset')
    engine = create_engine(os.environ[args.database_url_env])
    try:
        if args.setup:
            setup(engine,args.schema,args.corpus_schema)
        else:
            if not args.model_directory:
                parser.error('--model-directory required for explicit local indexing')
            from backend.filings.embeddings import LocalEmbedder
            print(json.dumps(index_corpus(engine,LocalEmbedder(args.model_directory),max_chunks=args.max_chunks,
                schema=args.schema,corpus_schema=args.corpus_schema)))
    finally:
        engine.dispose()


if __name__ == '__main__':
    main()
