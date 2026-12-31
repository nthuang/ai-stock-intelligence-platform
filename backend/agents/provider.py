"""Only agent Groq boundary: persistent reservations, no SDK retries, bounded I/O."""
import json
from contextvars import ContextVar
import os
from datetime import datetime, timezone
from sqlalchemy import select
from backend import ai_summary
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from langsmith import tracing_context
from backend.models import NewsUsage
from backend.news import setting
from backend.news_cache import exclusive
from backend.agents.budgets import BudgetExceeded


# Only the bounded CLI or authenticated dashboard installs a transport for this graph.
pilot_transport = ContextVar('pilot_transport', default=None)


def dashboard():
    from backend.agents.ondemand import Dashboard
    guard = pilot_transport.get()
    return guard if isinstance(guard, Dashboard) else None


def enabled():
    if dashboard():
        return True
    return ((os.getenv('DATA_MODE','live') == 'live' or
             os.getenv('DATA_MODE') == 'stored' and pilot_transport.get() is not None) and
            os.getenv('DEPLOYMENT_MODE','local') != 'public_demo' and
            os.getenv('RESEARCH_LLM_ENABLED','false').lower() == 'true' and
            bool(os.getenv('GROQ_API_KEY')))


def account(engine, *, tokens=0):
    """Namespaced counters in the existing durable usage ledger (16-character keys)."""
    now = datetime.now(timezone.utc)
    periods = [(now.strftime('ld:%Y%m%d'),setting('RESEARCH_LLM_DAILY_LIMIT',20)),
               (now.strftime('lm:%Y%m'),setting('RESEARCH_LLM_MONTHLY_LIMIT',200))]
    if tokens:
        periods = [(now.strftime('td:%Y%m%d'),None),(now.strftime('tm:%Y%m'),None)]
    # Isolated verification journals include the restored baseline in limit
    # checks but must leave all pre-existing period rows untouched.
    prefix = getattr(pilot_transport.get(), 'ledger_prefix', '')
    table = NewsUsage.__table__
    with exclusive(engine,'agent-llm-budget') as connection:
        if connection is None:
            raise BudgetExceeded('Persistent LLM ledger busy')
        def count(key):
            return connection.scalar(select(table.c.searches).where(table.c.period==key)) or 0

        counts = {key: count(prefix + key) for key, _ in periods}
        if not tokens and any(counts[key] + (count(key) if prefix else 0) >= limit
                              for key, limit in periods):
            raise BudgetExceeded('Persistent LLM limit reached')
        for period, _ in periods:
            key = prefix + period
            value = counts[period] + (tokens or 1)
            if connection.scalar(select(table.c.period).where(table.c.period==key)) is None:
                connection.execute(table.insert().values(period=key,searches=value))
            else:
                connection.execute(table.update().where(table.c.period==key).values(searches=value))
        connection.commit()  # Charge before network; failures are not refunded.


def complete(engine, budget, domain, system, context, *, seconds=20, slot=None):
    if not enabled():
        raise BudgetExceeded('Model generation disabled; using deterministic evidence')
    if guard := dashboard():
        return guard.complete(budget, domain, system, context, seconds, slot)
    pilot = pilot_transport.get()
    if pilot:
        system, context = pilot.prepare(system, context, domain, slot)
    encoded=json.dumps(context,sort_keys=True,default=str)
    if len(encoded)>120000:
        raise ValueError('Model context exceeds bounded input size')
    budget.reserve(domain,llm=True,slot=slot)
    if pilot:
        pilot.reserve(slot)
    account(engine)
    timeout = min(float(seconds),budget.remaining(),20.)
    if timeout<=0:
        raise BudgetExceeded('Research deadline reached')
    # This is the single physical model boundary. No framework or SDK retry is enabled.
    messages=ChatPromptTemplate.from_messages([('system','{system}'),('human','{context}')]).format_messages(
        system=system,context=encoded)
    model=ChatGroq(model=ai_summary.GROQ_MODEL,temperature=0,max_tokens=2000,
                   max_retries=0,timeout=timeout, **(pilot.options() if pilot else {}))
    # JSON mode is the compatibility path; application predicates still validate every claim.
    # No automatic capability probe or repair call spends another request.
    with tracing_context(enabled=False):
        response=model.bind(response_format={'type':'json_object'}).invoke(messages,config={'callbacks':[]})
    tokens=max(0,int((response.usage_metadata or {}).get('total_tokens',0)))
    if tokens:
        budget.add_tokens(tokens)
        account(engine,tokens=tokens)
    budget.check_deadline()
    content = response.content
    if not isinstance(content,str):
        raise ValueError('Expected text JSON output')
    if len(content)>32000:
        raise ValueError('Model response too large')
    if (response.response_metadata or {}).get('finish_reason')=='length':
        raise ValueError('Incomplete response')
    json.loads(content)  # The framework parser can otherwise salvage truncated JSON.
    data=JsonOutputParser().parse(content)
    if not isinstance(data,dict):
        raise ValueError('Expected a JSON object')
    return data
