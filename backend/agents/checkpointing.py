"""Optional PostgreSQL graph durability. Runtime resources never enter saved state."""
from contextlib import contextmanager
from datetime import datetime,timezone
from threading import Lock
from uuid import UUID,uuid4
import os
import re

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langsmith import tracing_context
from backend.agents.state import ResearchRequest,ResearchState,Limits
from backend.agents.budgets import Budget
from backend.agents.durability import ExecutionJournal
from backend.news import setting
from backend.news_cache import digest
from backend.checkpoint_migrations import v002_serializer as checkpoint_schema

_locks=[Lock() for _ in range(64)]
GRAPH_VERSION='langgraph-financial-v1'


class CheckpointUnavailable(RuntimeError):
    pass


def enabled():
    return not replay_only() and os.getenv('RESEARCH_CHECKPOINTS_ENABLED','false').lower()=='true' and os.getenv('DEPLOYMENT_MODE','local')!='public_demo'


def replay_only():
    return (os.getenv('DATA_MODE')=='stored' and os.getenv('DEPLOYMENT_MODE','local')=='local'
            and os.getenv('RESEARCH_REPLAY_ONLY','false').lower()=='true')


def can_replay():
    return enabled() or replay_only()


def schema_name(value=None):
    name=value or os.getenv('RESEARCH_CHECKPOINT_SCHEMA','research_graph')
    if not re.fullmatch(r'[a-z][a-z0-9_]{0,62}',name) or name in ('public','pg_catalog','information_schema'):
        raise ValueError('Use a dedicated checkpoint schema')
    return name


@contextmanager
def connection_for(engine,schema=None):
    if engine.dialect.name!='postgresql':raise CheckpointUnavailable('Durable research requires PostgreSQL')
    name=schema_name(schema);url=engine.url
    # Connection attributes are runtime-only; do not serialize this connection or its DSN.
    kwargs={k:v for k,v in {'host':url.host,'port':url.port,'user':url.username,'password':url.password,'dbname':url.database}.items() if v is not None}
    kwargs.update({k:v for k,v in url.query.items() if k in ('sslmode','sslrootcert','sslcert','sslkey','application_name')})
    try:
        with psycopg.connect(**kwargs,autocommit=True,row_factory=dict_row,
                             options='-csearch_path='+name,connect_timeout=5) as connection:
            yield connection
    except psycopg.Error:
        raise CheckpointUnavailable('Checkpoint database unavailable') from None


def setup(engine,*,schema=None):
    name=schema_name(schema)
    with connection_for(engine,name) as connection:
        connection.execute(sql.SQL('CREATE SCHEMA IF NOT EXISTS {}').format(sql.Identifier(name)))
        saver=PostgresSaver(connection,serde=JsonPlusSerializer(pickle_fallback=False,allowed_json_modules=[],allowed_msgpack_modules=[]))
        checkpoint_schema.setup(connection,saver)


@contextmanager
def saver_for(engine,*,schema=None):
    with connection_for(engine,schema) as connection:
        try:checkpoint_schema.verify(connection)
        except Exception:
            raise CheckpointUnavailable('Checkpoint schema unavailable; run explicit setup in an approved database') from None
        yield PostgresSaver(connection,serde=JsonPlusSerializer(pickle_fallback=False,allowed_json_modules=[],allowed_msgpack_modules=[]))


@contextmanager
def execution_lock(engine,thread_id):
    number=int(digest(['graph-execution',thread_id])[:15],16)
    lock=_locks[number%len(_locks)]
    if not lock.acquire(blocking=False):raise CheckpointUnavailable('Research execution already in progress')
    try:
        from sqlalchemy import text
        with engine.connect() as connection:
            acquired=connection.scalar(text('SELECT pg_try_advisory_lock(:key)'),{'key':number});connection.commit()
            if not acquired:raise CheckpointUnavailable('Research execution already in progress')
            try:yield
            finally:
                connection.rollback();connection.execute(text('SELECT pg_advisory_unlock(:key)'),{'key':number});connection.commit()
    finally:lock.release()


def execute(engine,request=None,*,thread_id=None,resume=False,limits=None,schema=None,interrupt_after=None,on_event=None,cancel=None):
    from backend.agents.graph import build_graph,ExecutionContext,report_of,resolve_limits
    from backend.agents import cache,provider
    if engine.dialect.name!='postgresql':raise CheckpointUnavailable('Durable research requires PostgreSQL')
    identifier=str(UUID(thread_id)) if thread_id else str(uuid4())
    context=ExecutionContext(engine,journal=ExecutionJournal(engine,identifier),cancel=cancel)
    config={'configurable':{'thread_id':identifier},'recursion_limit':32,
            'max_concurrency':4 if os.getenv('RESEARCH_PARALLEL','true').lower()=='true' else 2,'callbacks':[]}
    with execution_lock(engine,identifier),saver_for(engine,schema=schema) as saver:
        graph=build_graph(checkpointer=saver,interrupt_after=interrupt_after)
        snapshot=graph.get_state(config)
        if replay_only() and (not resume or snapshot.next):
            raise CheckpointUnavailable('Only completed research can be read in stored replay mode')
        if resume:
            if not snapshot.values:raise CheckpointUnavailable('Research execution not found')
            if snapshot.values.get('graph_version')!=GRAPH_VERSION:raise CheckpointUnavailable('Checkpoint methodology version differs')
            report=report_of(snapshot.values) if snapshot.values.get('report_state') else None
            if expired(snapshot,report):
                raise CheckpointUnavailable('Research checkpoint retention window expired')
            if report:
                from backend.filings.service import validate_saved
                if not validate_saved(engine,report,snapshot.values.get('collected')):
                    report.status='partial'
                    report.warnings.append('Original filing corpus/model or exact evidence unavailable; recovery did not replace it with newer disclosures.')
                    return report
            if not snapshot.next and report:return report
            if report:context.budget=Budget(report.limits,journal=context.journal,started_at=report.started_at,cancel=cancel)
            if snapshot.values.get('cache_status')=='miss' and provider.enabled():
                context.cache_key=snapshot.values.get('cache_key')
                if context.cache_key:
                    context.cache_lease=cache.singleflight(engine,context.cache_key)
                    context.cache_connection=context.cache_lease.__enter__()
                    if context.cache_connection is None:
                        context.close();raise CheckpointUnavailable('Equivalent research is in progress')
            inputs=None
        else:
            if snapshot.values:raise CheckpointUnavailable('Research execution already exists; use resume')
            req=ResearchRequest.model_validate(request.model_dump() if isinstance(request,ResearchRequest) else request)
            from backend.filings.service import pin_for_request
            inputs={'request':req.model_dump(mode='json'),'limits':resolve_limits(limits.model_dump() if isinstance(limits,Limits) else limits).model_dump(),
                    'filing_snapshot':pin_for_request(engine,req),
                    'thread_id':identifier,'graph_version':GRAPH_VERSION,'accepted_at':datetime.now(timezone.utc).isoformat(),
                    'collected':{},'collection_events':{}}
        output=snapshot.values
        try:
            with tracing_context(enabled=False):
                for mode,value in graph.stream(inputs,config,context=context,stream_mode=['values','custom']):
                    if mode=='values':output=value
                    elif on_event:on_event(value)
            report=report_of(output)
            latest=graph.get_state(config)
            if latest.next:
                report.status='partial';report.lifecycle='interrupted'
                report.warnings.append('Execution checkpoint saved; resume retains the original cutoff and charged attempts')
                report.usage=context.budget.usage.model_copy(deep=True)
            return report
        finally:context.close()


def describe(engine,thread_id,*,schema=None):
    """Private status only; never returns checkpoint internals or provider payloads."""
    from backend.agents.graph import build_graph,report_of
    identifier=str(UUID(thread_id))
    with saver_for(engine,schema=schema) as saver:
        snapshot=build_graph(checkpointer=saver).get_state({'configurable':{'thread_id':identifier}})
        if not snapshot.values:raise CheckpointUnavailable('Research execution not found')
        report=report_of(snapshot.values) if snapshot.values.get('report_state') else None
        is_expired=expired(snapshot,report)
        compatible=snapshot.values.get('graph_version')==GRAPH_VERSION
        return {'research_id':identifier,'resumable':not replay_only() and bool(snapshot.next) and compatible and not is_expired,
                'completed':not bool(snapshot.next),'expired':is_expired,'compatible':compatible}


def expired(snapshot,report):
    started=report.started_at if report else datetime.fromisoformat(
        snapshot.values.get('accepted_at') or snapshot.created_at)
    return (datetime.now(timezone.utc)-started).total_seconds()>setting('RESEARCH_CHECKPOINT_RETENTION_DAYS',7,1,30)*86400
