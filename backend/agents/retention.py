"""Explicit, bounded checkpoint cleanup. Never run automatically at API startup."""
import argparse
from datetime import datetime,timezone,timedelta
from sqlalchemy import select,text
from backend.agents.checkpointing import schema_name,saver_for,execution_lock,CheckpointUnavailable
from backend.agents.durability import ExecutionJournal
from backend.models import NewsCache
from backend.news import setting


def cleanup(engine,*,schema=None,limit=100,apply=False,now=None):
    """Remove expired graph payloads; retain minimal accounting tombstones forever.

    Checkpoint deletion and journal compaction share one database transaction. The
    execution lock excludes resume. Daily/monthly provider counters are untouched.
    A recent checkpoint conservatively delays cleanup beyond the resume deadline.
    """
    name=schema_name(schema)
    if not 1<=limit<=1000:raise ValueError('Cleanup limit must be between 1 and 1000')
    cutoff=(now or datetime.now(timezone.utc))-timedelta(days=setting('RESEARCH_CHECKPOINT_RETENTION_DAYS',7,1,30))
    with saver_for(engine,schema=name):pass  # Verify the pinned, isolated schema first.
    query=text(f'''SELECT thread_id FROM "{name}".checkpoints GROUP BY thread_id
        HAVING max((checkpoint->>'ts')::timestamptz)<:cutoff
        ORDER BY thread_id LIMIT :limit''')
    with engine.connect() as c:
        candidates=list(c.scalars(query,{'cutoff':cutoff,'limit':limit}))
    removed=busy=0
    if apply:
        for identifier in candidates:
            try:
                with execution_lock(engine,identifier),engine.begin() as c:
                    newest=c.scalar(text(f'''SELECT max((checkpoint->>'ts')::timestamptz)
                        FROM "{name}".checkpoints WHERE thread_id=:id'''),{'id':identifier})
                    if newest is None or newest>=cutoff:continue
                    journal=ExecutionJournal(engine,identifier)
                    payload=c.scalar(select(NewsCache.payload).where(NewsCache.key==journal.key)) or {}
                    tombstone={'retired':True,'usage':payload.get('usage',{}),
                        'retired_at':(now or datetime.now(timezone.utc)).isoformat()}
                    table=NewsCache.__table__
                    exists=c.scalar(select(table.c.key).where(table.c.key==journal.key))
                    values={'payload':tombstone,'expires_at':0.}
                    if exists:c.execute(table.update().where(table.c.key==journal.key).values(**values))
                    else:c.execute(table.insert().values(key=journal.key,**values))
                    for table_name in ('checkpoint_writes','checkpoint_blobs','checkpoints'):
                        c.execute(text(f'DELETE FROM "{name}".{table_name} WHERE thread_id=:id'),{'id':identifier})
                    removed+=1
            except CheckpointUnavailable:
                busy+=1
    return {'candidates':len(candidates),'removed':removed,'busy':busy,'dry_run':not apply}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true',help='Delete expired checkpoint payloads; default is dry run')
    parser.add_argument('--limit',type=int,default=100)
    args=parser.parse_args()
    from backend.db import engine
    try:print(cleanup(engine,limit=args.limit,apply=args.apply))
    except Exception as exc:raise SystemExit('Checkpoint cleanup failed ('+type(exc).__name__+')') from None
