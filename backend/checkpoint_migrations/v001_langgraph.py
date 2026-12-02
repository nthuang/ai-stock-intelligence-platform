"""Revision 1: pinned PostgresSaver schema, isolated from application migrations."""
from importlib.metadata import version
from psycopg import sql

REVISION=1
PACKAGE_VERSION='3.2.1'


def setup(connection,saver):
    if version('langgraph-checkpoint-postgres')!=PACKAGE_VERSION:
        raise RuntimeError('Checkpoint package differs from the reviewed schema revision')
    existing=connection.execute("SELECT tablename FROM pg_tables WHERE schemaname=current_schema()").fetchall()
    names={r['tablename'] for r in existing}
    if names and 'research_schema_revision' not in names:
        raise RuntimeError('Refusing an unversioned nonempty checkpoint schema')
    if names:
        verify(connection)
    saver.setup()  # Explicit operation; this package owns its pinned internal migration ledger.
    connection.execute('CREATE TABLE IF NOT EXISTS research_schema_revision (version integer PRIMARY KEY, package_version text NOT NULL)')
    connection.execute('INSERT INTO research_schema_revision VALUES (%s,%s) ON CONFLICT (version) DO NOTHING',(REVISION,PACKAGE_VERSION))
    verify(connection)


def verify(connection):
    rows=connection.execute('SELECT version,package_version FROM research_schema_revision ORDER BY version').fetchall()
    if rows!=[{'version':REVISION,'package_version':PACKAGE_VERSION}]:
        raise RuntimeError('Unsupported checkpoint schema; run the explicit setup command')
