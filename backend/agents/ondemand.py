"""Private dashboard only. Graph reads stay on the read-only engine."""
import json
import os
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import httpx
from sqlalchemy import create_engine, select

from backend.agents import provider
from backend.agents.budgets import BudgetExceeded
from backend.models import NewsCache, NewsUsage
from backend.news import setting
from backend.news_cache import exclusive, read_cache, write_cache, digest

MODEL = 'openai/gpt-oss-120b'
URL = 'https://api.groq.com/openai/v1/chat/completions'
RECEIPT = digest(['groq-dashboard-receipt-v1'])


@lru_cache(maxsize=1)
def writer(url):
    return create_engine(url, pool_pre_ping=True, hide_parameters=True,
                         connect_args={'options': '-c role=observatory_ai -c default_transaction_read_only=off'})


def analyze(engine, request):
    from backend.agents.graph import run
    if not (os.getenv('ASK_AI') == 'enabled' and os.getenv('DEPLOYMENT_MODE') == 'local'
            and os.getenv('DATA_MODE') == 'stored' and os.getenv('RESEARCH_API_KEY')
            and os.getenv('GROQ_MODEL') == MODEL):
        return run(engine, request)
    guard = Dashboard(writer(engine.url))
    token = provider.pilot_transport.set(guard)
    try:
        report = run(engine, request, limits={'llm_calls': 2, 'news_calls': 0, 'seconds': 65, 'steps': 32})
        if guard.notice:
            report.warnings.insert(0, guard.notice)
        return report
    finally:
        provider.pilot_transport.reset(token)


def periods(now):
    return {
        now.strftime('ld:%Y%m%d'): min(20, setting('RESEARCH_LLM_DAILY_LIMIT', 20)),
        now.strftime('lm:%Y%m'): setting('RESEARCH_LLM_MONTHLY_LIMIT', 400),
        now.strftime('td:%Y%m%d'): setting('ASK_DAILY_TOKENS', 100000),
        now.strftime('tm:%Y%m'): setting('ASK_MONTHLY_TOKENS', 1500000, maximum=50000000),
    }


class Dashboard:
    def __init__(self, db):
        self.db = db
        self.attempts = 0
        self.notice = ''

    def complete(self, budget, domain, system, context, seconds, slot):
        if self.notice or self.attempts >= 2 or slot == 'synthesis':
            raise BudgetExceeded('Dashboard call limit')
        self.notice = 'Live AI unavailable. Showing supported stored evidence.'
        budget.reserve(domain, llm=True, slot=slot)
        key = Path('/srv/keys/groq').read_text().strip()
        if not key:
            raise BudgetExceeded('Model key unavailable')
        context = dict(context, tools=[], tool_scope='Return an empty tool_calls list. Use only supplied evidence.')
        encoded = json.dumps(context, sort_keys=True, default=str)
        if len(encoded) > 120000:
            raise BudgetExceeded('Input too large')
        system += ' Select at most two findings. No tools. Copy any supplied news selection exactly.'
        body = dict(model=MODEL, temperature=0, max_tokens=2000, response_format={'type':'json_object'},
                    messages=[dict(role='system', content=system), dict(role='user', content=encoded)])
        # UTF-8 byte bound for input, plus chat framing and maximum completion.
        hold = len((system + encoded).encode()) + 2512
        timeout = min(20., seconds, budget.remaining())
        if timeout <= 0:
            raise BudgetExceeded('Deadline reached')
        req = httpx.Request('POST', URL, json=body, headers={'Authorization': 'Bearer '+key},
                            extensions={'timeout': httpx.Timeout(timeout).as_dict()})
        with exclusive(self.db, 'agent-llm-budget') as c:
            if c is None:
                raise BudgetExceeded('Concurrent question')
            reply = self.dispatch(c, req, hold)
        budget.add_tokens(reply['usage']['total_tokens'])
        budget.check_deadline()
        choice = reply['choices'][0]
        content = choice['message']['content']
        if choice['finish_reason'] != 'stop' or len(content) > 32000:
            raise ValueError('Incomplete reply')
        result = json.loads(content)
        if not isinstance(result, dict) or result.get('tool_calls'):
            raise ValueError('Unsupported reply')
        self.notice = ''
        return result

    def dispatch(self, c, req, hold):
        usage = NewsUsage.__table__
        cache = NewsCache.__table__
        now = datetime.now(timezone.utc)
        last = read_cache(c, cache, RECEIPT, now.timestamp()) or {}
        if last.get('pending'):
            self.notice = 'Previous AI request needs review. Showing stored evidence.'
            raise BudgetExceeded('Unresolved dispatch')
        counts = {}
        for period, limit in periods(now).items():
            current = c.scalar(select(usage.c.searches).where(usage.c.period == period))
            count = (current or 0) + (hold if period.startswith('t') else 1)
            if count > limit:
                self.notice = 'AI request or token limit reached. Showing stored evidence.'
                raise BudgetExceeded('Limit reached')
            counts[period] = (current, count)
        for period, (current, count) in counts.items():
            if current is None:
                c.execute(usage.insert().values(period=period, searches=count))
            else:
                c.execute(usage.update().where(usage.c.period == period).values(searches=count))
        receipt = dict(started=now.isoformat(), pending=True, reserved=hold)
        # write_cache commits the counters and pending marker together before HTTP.
        write_cache(c, cache, RECEIPT, receipt, 253402300799.)
        self.attempts += 1
        with httpx.HTTPTransport(retries=0, trust_env=False) as transport:
            response = transport.handle_request(req)
            try:
                data = bytearray()
                for chunk in response.iter_bytes():
                    data.extend(chunk)
                    if len(data) > 512000:
                        raise ValueError('Oversized model reply')
            finally:
                response.close()
        status = response.status_code
        if status != 200:
            write_cache(c, cache, RECEIPT, dict(receipt, pending=False, status=status), 253402300799.)
            raise BudgetExceeded('Provider declined')
        reply = json.loads(data)
        actual = reply['usage']['total_tokens']
        if type(actual) is not int or not 0 < actual <= hold:
            raise ValueError('Invalid token receipt')
        for period, (_, count) in counts.items():
            if period.startswith('t'):
                c.execute(usage.update().where(usage.c.period == period).values(searches=count-hold+actual))
        write_cache(c, cache, RECEIPT, dict(receipt, pending=False, status=status, tokens=actual), 253402300799.)
        return reply
