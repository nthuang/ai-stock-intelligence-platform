"""Durable request accounting: replay never repeats an ambiguous provider attempt."""
from datetime import datetime,timezone,timedelta
from sqlalchemy import select
from backend.models import NewsCache
from backend.news_cache import exclusive,digest
from backend.agents.state import Usage,Limits
from backend.agents.budgets import Budget,BudgetExceeded


class ExecutionJournal:
    def __init__(self,engine,thread_id):
        self.engine=engine;self.thread_id=thread_id
        self.key=digest(['graph-request-accounting-v1',thread_id])

    def _read(self,connection):
        # Expiry never silently forgets charged attempts. Resume enforces retention separately.
        return connection.scalar(select(NewsCache.payload).where(NewsCache.key==self.key))

    def _write(self,connection,payload):
        table=NewsCache.__table__
        exists=connection.scalar(select(table.c.key).where(table.c.key==self.key))
        values={'payload':payload,'expires_at':(datetime.now(timezone.utc)+timedelta(days=7)).timestamp()}
        if exists:connection.execute(table.update().where(table.c.key==self.key).values(**values))
        else:connection.execute(table.insert().values(key=self.key,**values))
        connection.commit()

    def initialize(self,limits,started_at):
        with exclusive(self.engine,'graph-usage:'+self.thread_id) as connection:
            if connection is None:raise BudgetExceeded('Execution ledger busy')
            payload=self._read(connection)
            if payload is None:
                payload={'usage':Usage().model_dump(),'slots':{},'limits':limits.model_dump(),
                         'started_at':started_at.isoformat()}
                self._write(connection,payload)
            elif payload.get('retired'):
                raise BudgetExceeded('Research execution has been retired')
            elif payload['limits']!=limits.model_dump():
                raise ValueError('Cannot change limits when resuming research')
            return Usage.model_validate(payload['usage'])

    def reserve(self,domain,*,tool=False,llm=False,news=False,slot=None):
        with exclusive(self.engine,'graph-usage:'+self.thread_id) as connection:
            if connection is None:raise BudgetExceeded('Execution ledger busy')
            payload=self._read(connection)
            if payload is None:raise BudgetExceeded('Execution ledger unavailable')
            if llm or news:
                if not slot:raise BudgetExceeded('A durable provider attempt identifier is required')
                key=('llm:' if llm else 'news:')+slot
                if key in payload['slots']:
                    raise BudgetExceeded('Provider attempt already reserved; automatic replay is blocked')
                payload['slots'][key]={'domain':domain,'reserved_at':datetime.now(timezone.utc).isoformat()}
            local=Budget(Limits.model_validate(payload['limits']))
            local.usage=Usage.model_validate(payload['usage'])
            local.reserve(domain,tool=tool,llm=llm,news=news)
            payload['usage']=local.usage.model_dump()
            self._write(connection,payload)
            return local.usage

    def add_tokens(self,count):
        with exclusive(self.engine,'graph-usage:'+self.thread_id) as connection:
            if connection is None:raise BudgetExceeded('Execution ledger busy')
            payload=self._read(connection)
            if payload is None:raise BudgetExceeded('Execution ledger unavailable')
            usage=Usage.model_validate(payload['usage']);usage.tokens+=max(0,int(count))
            payload['usage']=usage.model_dump();self._write(connection,payload)
            return usage
