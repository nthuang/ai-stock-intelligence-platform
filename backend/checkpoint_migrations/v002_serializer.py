"""Explicit revision 2: reviewed identical saver DDL, supported meteorjson serializer."""
from importlib.metadata import version
from hashlib import sha256
import json
from pathlib import Path
from backend.checkpoint_migrations import v001_langgraph

PACKAGE_VERSION='3.3.0'
EXPECTED=[{'version':1,'package_version':'3.2.1'},{'version':2,'package_version':PACKAGE_VERSION}]
REVIEW=json.loads(Path(__file__).with_name('serializer_review.json').read_text())


def reviewed_package():
    from langgraph.checkpoint.postgres.base import BasePostgresSaver
    if version('langgraph-checkpoint-postgres')!=PACKAGE_VERSION:raise RuntimeError('Unreviewed checkpoint package')
    fingerprint=sha256(json.dumps(BasePostgresSaver.MIGRATIONS,sort_keys=True).encode()).hexdigest()
    if fingerprint!=REVIEW['migrations_sha256']:raise RuntimeError('Checkpoint schema differs from reviewed serializer compatibility fingerprint')


def setup(connection,saver):
    reviewed_package()
    names={r['tablename'] for r in connection.execute('SELECT tablename FROM pg_tables WHERE schemaname=current_schema()').fetchall()}
    if names:
        if 'research_schema_revision' not in names:raise RuntimeError('Refusing an unversioned nonempty checkpoint schema')
        rows=connection.execute('SELECT version,package_version FROM research_schema_revision ORDER BY version').fetchall()
        if rows!=EXPECTED:v001_langgraph.verify(connection)
    saver.setup() # Reviewed 3.2.1/3.3.0 internal MIGRATIONS lists are exactly equal.
    connection.execute('CREATE TABLE IF NOT EXISTS research_schema_revision (version integer PRIMARY KEY, package_version text NOT NULL)')
    for row in EXPECTED:
        connection.execute('INSERT INTO research_schema_revision VALUES (%s,%s) ON CONFLICT (version) DO NOTHING',(row['version'],row['package_version']))
    verify(connection)


def verify(connection):
    reviewed_package()
    rows=connection.execute('SELECT version,package_version FROM research_schema_revision ORDER BY version').fetchall()
    if rows!=EXPECTED:raise RuntimeError('Unsupported checkpoint schema; run explicit setup for reviewed serializer migration')
