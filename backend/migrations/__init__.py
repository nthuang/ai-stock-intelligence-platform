"""Explicit, forward-only, transactionally versioned schema migrations.

Frozen revision metadata avoids a runtime dependency on evolving application models.
No seed data or automatic stamping of unknown schemas is performed.
"""
from datetime import datetime, timezone
from sqlalchemy import MetaData, Table, Column, Integer, DateTime, Float, inspect, select, text
from backend.migrations.v001_baseline import Base as Baseline

ledger = Table('schema_revisions', MetaData(), Column('version', Integer, primary_key=True),
               Column('applied_at', DateTime(timezone=True), nullable=False))


def revisions():
    from backend.migrations.v002_financials import Base as Financials
    from backend.migrations.v003_news import Base as News
    from backend.migrations.v004_portfolios import Base as Portfolios
    return [(1, Baseline.metadata), (2, Financials.metadata), (3,News.metadata),(4,Portfolios.metadata)]


def verify(connection, metadata):
    """Fail closed on column, type, nullability, key, index or constraint drift."""
    inspector = inspect(connection)
    for table in metadata.sorted_tables:
        actual = {c['name']: c for c in inspector.get_columns(table.name)}
        if set(actual) != set(table.c.keys()):
            raise RuntimeError(f'Incompatible columns: {table.name}; migration refused')
        for column in table.c:
            found = actual[column.name]
            expected = column.type
            kind = found['type']
            def attribute(type_, key):
                value = getattr(type_, key, None)
                if key == 'precision' and isinstance(type_, Float) and value is None and connection.dialect.name == 'postgresql':
                    return 53  # PostgreSQL FLOAT without a precision is double precision.
                return value
            if found.get('default') and not (column.primary_key and str(found['default']).startswith('nextval(')):
                raise RuntimeError(f'Unexpected server default: {table.name}.{column.name}')
            if (kind._type_affinity != expected._type_affinity or
                any(attribute(kind, key) != attribute(expected, key)
                    for key in (('length', 'precision', 'scale', 'timezone') if connection.dialect.name == 'postgresql' else ('length', 'precision', 'scale'))) or
                (not column.primary_key and found['nullable'] != column.nullable)):
                raise RuntimeError(f'Incompatible column: {table.name}.{column.name}; migration refused')
        if set(inspector.get_pk_constraint(table.name)['constrained_columns']) != {c.name for c in table.primary_key}:
            raise RuntimeError(f'Incompatible primary key: {table.name}')
        from sqlalchemy import UniqueConstraint
        expected_unique = {tuple(c.name for c in constraint.columns) for constraint in table.constraints if isinstance(constraint, UniqueConstraint)}
        actual_unique = {tuple(c['column_names']) for c in inspector.get_unique_constraints(table.name)}
        if expected_unique != actual_unique:
            raise RuntimeError(f'Incompatible unique constraints: {table.name}')
        expected_indexes = {(index.name, tuple(c.name for c in index.columns), bool(index.unique)) for index in table.indexes}
        actual_indexes = {(index['name'], tuple(index['column_names']), bool(index['unique'])) for index in inspector.get_indexes(table.name) if not index.get('duplicates_constraint')}
        if expected_indexes != actual_indexes or inspector.get_foreign_keys(table.name) or inspector.get_check_constraints(table.name):
            raise RuntimeError(f'Incompatible indexes or constraints: {table.name}')


def upgrade(engine):
    with engine.begin() as connection:
        if engine.dialect.name == 'postgresql':
            connection.execute(text("SET LOCAL lock_timeout = '10s'"))
            connection.execute(text('SELECT pg_advisory_xact_lock(73190422)'))
        existing = set(inspect(connection).get_table_names())
        known = set(Baseline.metadata.tables)
        if 'schema_revisions' not in existing:
            if existing:
                if existing != known:
                    raise RuntimeError('Unknown or partial unversioned schema; migration refused')
                verify(connection, Baseline.metadata)
            else:
                Baseline.metadata.create_all(connection)
            ledger.create(connection)
            connection.execute(ledger.insert().values(version=1, applied_at=datetime.now(timezone.utc)))
        else:
            verify(connection, ledger.metadata)
        applied = list(connection.execute(select(ledger.c.version).order_by(ledger.c.version)).scalars())
        if applied not in [list(range(1,n+1)) for n in range(1,len(revisions())+1)]:
            raise RuntimeError('Unknown migration revision sequence')
        expected_tables = {'schema_revisions'}
        for version, metadata in revisions():
            if version in applied:
                verify(connection, metadata)
                expected_tables.update(metadata.tables)
        if set(inspect(connection).get_table_names()) != expected_tables:
            raise RuntimeError('Unknown tables in versioned schema; migration refused')
        for version, metadata in revisions():
            if version not in applied:
                metadata.create_all(connection)
                verify(connection, metadata)
                connection.execute(ledger.insert().values(version=version, applied_at=datetime.now(timezone.utc)))
    return revisions()[-1][0]


def require_current(engine):
    with engine.connect() as connection:
        if 'schema_revisions' not in inspect(connection).get_table_names() or list(connection.execute(select(ledger.c.version).order_by(ledger.c.version)).scalars()) != [version for version,_ in revisions()]:
            raise RuntimeError('Run python -m backend.migrations before ingestion/API startup')

        verify(connection, ledger.metadata)
        for _, metadata in revisions():
            verify(connection, metadata)
        expected = {'schema_revisions'} | {table for _, metadata in revisions() for table in metadata.tables}
        if set(inspect(connection).get_table_names()) != expected:
            raise RuntimeError('Unknown tables in application schema')
