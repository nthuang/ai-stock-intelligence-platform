"""Only agent Groq boundary: persistent reservations, no SDK retries, bounded I/O."""
import json
import os
from datetime import datetime, timezone
from sqlalchemy import select
from backend import ai_summary
from backend.models import NewsUsage
from backend.news import setting
from backend.news_cache import exclusive
from backend.agents.budgets import BudgetExceeded


def enabled():
    return (os.getenv('DATA_MODE','live') == 'live' and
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
    table = NewsUsage.__table__
    with exclusive(engine,'agent-llm-budget') as connection:
        if connection is None:
            raise BudgetExceeded('Persistent LLM ledger busy')
        counts = {key:connection.scalar(select(table.c.searches).where(table.c.period==key)) or 0 for key,_ in periods}
        if not tokens and any(counts[key]>=limit for key,limit in periods):
            raise BudgetExceeded('Persistent LLM limit reached')
        for key,_ in periods:
            value = counts[key] + (tokens or 1)
            if connection.scalar(select(table.c.period).where(table.c.period==key)) is None:
                connection.execute(table.insert().values(period=key,searches=value))
            else:
                connection.execute(table.update().where(table.c.period==key).values(searches=value))
        connection.commit()  # Charge before network; failures are not refunded.


def complete(engine, budget, domain, system, context, *, seconds=20):
    if not enabled():
        raise BudgetExceeded('Model generation disabled; using deterministic evidence')
    encoded=json.dumps(context,sort_keys=True,default=str)
    if len(encoded)>120000:
        raise ValueError('Model context exceeds bounded input size')
    budget.reserve(domain,llm=True)
    account(engine)
    timeout = min(float(seconds),budget.remaining(),20.)
    if timeout<=0:
        raise BudgetExceeded('Research deadline reached')
    # Legacy research()/generate_summary() are deliberately not nested here.
    # Their independently configured SDK retries cannot evade this boundary.
    client = ai_summary._get_client().with_options(max_retries=0,timeout=timeout)
    response = client.chat.completions.create(model=ai_summary.GROQ_MODEL,temperature=0,
        max_completion_tokens=2000,response_format={'type':'json_object'},
        messages=[{'role':'system','content':system},
                  {'role':'user','content':encoded}])
    tokens = max(0,int(getattr(getattr(response,'usage',None),'total_tokens',0) or 0))
    if tokens:
        budget.add_tokens(tokens)
        account(engine,tokens=tokens)
    budget.check_deadline()
    content = response.choices[0].message.content or ''
    if len(content)>32000:
        raise ValueError('Model response too large')
    data=json.loads(content)
    if not isinstance(data,dict):
        raise ValueError('Expected a JSON object')
    return data
