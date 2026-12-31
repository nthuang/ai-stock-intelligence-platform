"""Observation-aware report cache and cross-worker single flight; no new schema."""
from contextlib import contextmanager
from threading import Lock
from time import time
from sqlalchemy import text
from backend.models import NewsCache
from backend.news_cache import digest,read_cache,write_cache
from backend import ai_summary
from backend.agents.validation import VERSION
from backend.valuation import VERSION as VALUATION_VERSION

_locks=[Lock() for _ in range(64)]


def key_for(state):
    def stable(value, field=None):
        if isinstance(value,dict):
            # Runtime timings vary on identical pinned retrievals. Preserve
            # ranks, scores, exact excerpts, identities and all other diagnostics.
            return {k:stable(v,k) for k,v in value.items()
                    if k not in ('analysis_cutoff','cache_hit','cache_expires_at')
                    and not (field=='diagnostics' and k in ('embedding_ms','elapsed_ms'))}
        if isinstance(value,list): return [stable(v) for v in value]
        return value
    return digest(['agent-report-market-policy-v3',VERSION,VALUATION_VERSION,ai_summary.GROQ_MODEL,state.request.model_dump(mode='json'),
                   state.filing_snapshot,state.analysis_cutoff.isoformat() if state.filing_snapshot else None,
                   stable([r.model_dump(mode='json') for r in state.results])])


@contextmanager
def singleflight(engine,key):
    number=int(key[:15],16)
    lock=_locks[number%len(_locks)]
    if not lock.acquire(blocking=False):
        yield None; return
    try:
        with engine.connect() as connection:
            acquired=True
            if engine.dialect.name=='postgresql':
                acquired=connection.scalar(text('SELECT pg_try_advisory_lock(:key)'),{'key':number})
                connection.commit()
            if not acquired:
                yield None; return
            try:
                yield connection
            finally:
                connection.rollback()
                if engine.dialect.name=='postgresql':
                    connection.execute(text('SELECT pg_advisory_unlock(:key)'),{'key':number})
                    connection.commit()
    finally:
        lock.release()


def read(connection,key):
    value=read_cache(connection,NewsCache.__table__,key,time())
    connection.commit()
    return value


def write(connection,key,state):
    # Partial generation is deliberately not reused as a successful report.
    if not state.analysts or any(a.status!='completed' for a in state.analysts): return
    from backend.news import setting
    write_cache(connection,NewsCache.__table__,key,
        {'analysts':[a.model_dump(mode='json') for a in state.analysts],'report':state.report,
         'results':[r.model_dump(mode='json') for r in state.results]},
        time()+setting('RESEARCH_CACHE_TTL_SECONDS',300,1,3600))
