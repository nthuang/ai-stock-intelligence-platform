"""Fresh/upgrade/restore acceptance using ONLY new random disposable databases.

Requires TEST_DATABASE_URL on a disposable cluster and matching pg_dump/pg_restore
clients. No DB selected by the application/private .env is read. No SEC requests.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from uuid import uuid4
from hashlib import sha256
from sqlalchemy import create_engine, text, select


class SyntheticTokenizer:
    version = 'database-acceptance-synthetic-word-v1'
    def offsets(self, value):
        return [(match.start(), match.end()) for match in re.finditer(r'\S+', value)]


class SyntheticEmbedder:
    dimension = 384
    manifest = {'synthetic':True,'method':'restore-acceptance-onehot-v1','dimension':384}
    version = sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()
    def encode(self, texts, *, query=False):
        return [[1.0]+[0.0]*383 for value in texts]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pg-bin', default='', help='Matching PostgreSQL client binary directory')
    parser.add_argument('--docker-container', help='Use matching clients inside a disposable test container')
    parser.add_argument('--output')
    args = parser.parse_args()
    url = os.environ.get('TEST_DATABASE_URL','')
    if not url.startswith('postgresql'):
        parser.error('Set TEST_DATABASE_URL to a disposable PostgreSQL cluster')
    base = create_engine(url, isolation_level='AUTOCOMMIT')
    names = ['rag_verify_'+uuid4().hex for _ in range(2)]
    engines = []
    created = []
    try:
        with base.connect() as connection:
            for name in names:
                connection.execute(text(f'CREATE DATABASE "{name}" TEMPLATE template0 ENCODING \'UTF8\''))
                created.append(name)
        source, target = [create_engine(base.url.set(database=name).update_query_dict({'options':'-csearch_path=public'})) for name in names]
        engines.extend([source,target])
        from backend.migrations import upgrade, require_current
        from backend.filings import infrastructure, storage, indexing
        from backend.models import FinancialCompany, FinancialFiling
        from backend.financial_data import digest
        now = datetime.now(timezone.utc)
        company = dict(ticker='DEMO',cik='0000000001',name='SYNTHETIC restore acceptance',sic=None,
            provider='fixture',retrieved_at=now,synthetic=True)
        accession = '0000000001-26-000001'
        filing = dict(id=digest(['DEMO',accession]),ticker='DEMO',accession=accession,form='10-K',filed=now.date(),
            accepted_at=now,report_date=now.date(),source_url='https://example.invalid/synthetic',retrieved_at=now)
        # Upgrade the existing v2 app with a pre-existing financial identity/filing.
        upgrade(source)
        with source.begin() as connection:
            connection.execute(FinancialCompany.__table__.insert().values(**company))
            connection.execute(FinancialFiling.__table__.insert().values(**filing))
        storage.setup(source)
        infrastructure.setup(source)
        infrastructure.setup(source)
        require_current(source)
        from backend.filings.ingestion import primary_url
        with source.begin() as connection:
            identifier, count = storage.store_document(connection,filing,company,
                b'<h1>Business</h1><p>SYNTHETIC restore fixture. We build fictional sensors.</p>',
                SyntheticTokenizer(),retrieved_at=now,source_url=primary_url(company['cik'],accession,'synthetic.htm'))
            version = storage.corpus_version(connection)
            cosine = connection.scalar(text("SELECT '[1,0,0]'::public.vector <=> '[1,0,0]'::public.vector"))
            if cosine != 0:
                raise AssertionError('Unexpected pgvector cosine distance')
        indexing.setup(source)
        indexed = indexing.index_corpus(source,SyntheticEmbedder())
        assert indexed['status']=='ok'
        # A fresh app + extension installation must also work.
        upgrade(target)
        storage.setup(target)
        indexing.setup(target)
        # Reset ONLY this just-created target before full custom-format restore.
        for engine in engines:
            engine.dispose()
        with base.connect() as connection:
            connection.execute(text(f'DROP DATABASE "{names[1]}"'))
            created.remove(names[1])
            connection.execute(text(f'CREATE DATABASE "{names[1]}" TEMPLATE template0 ENCODING \'UTF8\''))
            created.append(names[1])
        credentials = {**os.environ, 'PGHOST':base.url.host or base.url.query.get('host') or os.getenv('PGHOST','localhost'),
                       'PGPORT':str(base.url.port or base.url.query.get('port') or os.getenv('PGPORT',5432)),
            'PGUSER':base.url.username or '', 'PGPASSWORD':base.url.password or ''}
        credentials.pop('PGOPTIONS',None)
        with tempfile.TemporaryDirectory(prefix='rag-restore-') as directory:
            dump = str(Path(directory)/'corpus.dump')
            def run(tool, arguments, *, input_path=None, output_path=None):
                command = ([str(Path(args.pg_bin)/tool) if args.pg_bin else tool] if not args.docker_container else
                    ['docker','exec','-i','-e','PGHOST','-e','PGPORT','-e','PGUSER','-e','PGPASSWORD',args.docker_container,tool])
                with open(input_path,'rb') if input_path else open(os.devnull,'rb') as source_file:
                    with open(output_path,'wb') if output_path else open(os.devnull,'wb') as target_file:
                        result = subprocess.run([*command,*arguments],env=credentials,
                            stdin=source_file,stdout=target_file,stderr=subprocess.PIPE,timeout=60)
                if result.returncode:
                    raise RuntimeError(f'{tool} failed; inspect matching client/server versions and disposable permissions')
            run('pg_dump',['--format=custom','--no-owner','--no-acl','--dbname',names[0]],output_path=dump)
            run('pg_restore',['--exit-on-error','--no-owner','--no-acl','--dbname',names[1]],input_path=dump)
        require_current(target)
        with target.connect() as connection:
            infrastructure.verify(connection)
            index_tables = indexing.verify(connection)
            assert connection.scalar(select(index_tables['corpus_versions'].c.id)) == indexed['corpus_version']
            expected = storage.verify(connection)
            chunk_text = connection.scalar(select(expected['sec_document_chunks'].c.original_text))
            assert connection.scalar(select(index_tables['sec_chunk_embeddings'].c.content_hash)) == sha256(chunk_text.encode()).hexdigest()
            assert connection.scalar(select(index_tables['embedding_model_versions'].c.id)) == SyntheticEmbedder.version
            from backend.filings.indexing import vector_literal
            restored_distance = connection.scalar(text('SELECT embedding OPERATOR(public.<=>) CAST(:vector AS public.vector) '
                'FROM financial_rag.sec_chunk_embeddings'),{'vector':vector_literal([1.0]+[0.0]*383)})
            assert restored_distance == 0
            assert storage.corpus_version(connection) == version
            row = connection.execute(select(expected['sec_documents'])).mappings().one()
            assert row['id'] == identifier and 'SYNTHETIC restore fixture' in row['source_text']
            assert connection.scalar(select(FinancialCompany.name)) == company['name']
            server_version = connection.scalar(text('SHOW server_version'))
        report = {'postgresql':server_version,'pgvector':infrastructure.VECTOR_VERSION,
            'fresh_setup':True,'existing_app_upgrade':True,'repeat_setup':True,
            'custom_format_dump_restore':True,'corpus_hash_preserved':True,'identity_preserved':True,
            'cosine_distance':cosine,'chunks':count,'live_data_touched':False}
        report['embedding_snapshot_restored'] = True
        output = json.dumps(report,indent=2)+'\n'
        print(output)
        if args.output:
            Path(args.output).write_text(output)
    finally:
        for engine in engines:
            engine.dispose()
        with base.connect() as connection:
            for name in created:
                if not re.fullmatch(r'rag_verify_[0-9a-f]{32}',name):
                    raise RuntimeError('Refusing cleanup of an unrecognized database name')
                connection.execute(text(f'DROP DATABASE "{name}"'))
        base.dispose()


if __name__ == '__main__':
    main()
