"""Single-use matched Groq verification. No API startup or ingestion."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
from uuid import uuid4

import httpx
from sqlalchemy import create_engine, text

from backend.agents.cache import key_for
from backend.news_cache import digest, exclusive
from scripts import groq_pilot as original
from scripts.groq_pilot import CASES, CORPUS, CUTOFF, ROUTES, Limits, cp, provider, question, service, supervisor

LIVE = 'market_groq_followup_20261228'
DRY = 'market_groq_followup_dry3_20261228'
SCHEMA = 'research_groq_followup'
MODEL = 'openai/gpt-oss-120b'
ORDER = (0, 1, 2, 4, 6, 3)
SOURCES = {
    'stock_prices': 2505, 'financial_observations': 10102, 'financial_filings': 210,
    'sec_corpus_v3.sec_documents': 6, 'sec_corpus_v3.sec_document_sections': 106,
    'sec_corpus_v3.sec_document_chunks': 930, 'financial_rag_v3.sec_chunk_embeddings': 930,
    'financial_rag_v3.corpus_members': 930, 'news_observations': 27, 'news_sentiments': 27,
    'portfolios': 0, 'portfolio_transactions': 0, 'financial_provider_cache': None,
    'watchlist': None, 'stock_observations': None, 'financial_provider_budget': None,
    'financial_rag_v3.corpus_versions': None,
}


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def identity(engine, target):
    with engine.connect() as c:
        db = c.execute(text("""SELECT current_database(), current_setting('port'),
            inet_server_addr(), current_schema(),
            (SELECT id FROM financial_rag_v3.corpus_versions WHERE complete)""")).one()
        require(tuple(db) == (target, '55491', None, 'public', CORPUS), 'Unexpected target')
        rows = {}
        for table, expected in SOURCES.items():
            count, fingerprint = c.execute(text(f"""
                SELECT count(*), md5(string_agg(h, '' ORDER BY h))
                FROM (SELECT md5(row_to_json(t)::text) h FROM {table} t) hashes""")).one()
            require(expected is None or count == expected, 'Unexpected count for ' + table)
            rows[table] = [count, fingerprint]
        rows['baseline'] = dict(c.execute(text("""SELECT period, searches FROM news_usage
            WHERE period NOT LIKE 'gp2:%' AND period NOT LIKE 'g2%'""")).all())
        require(all(rows['baseline'].get(k) == v for k, v in {
            'gp1:logical': 13, 'gp1:http': 13, 'lm:202612': 13, 'tm:202612': 28435
        }.items()), 'Unexpected baseline')
    rows['pin'] = service.pin(engine)
    require(rows['pin'].get('corpus_version') == CORPUS, 'Unexpected pin')
    return rows


def counters(engine):
    with engine.connect() as c:
        return dict(c.execute(text("""SELECT period, searches FROM news_usage
            WHERE period LIKE 'gp2:%' OR period LIKE 'g2%'""")).all())


class Followup(original.Guard):
    ledger_prefix = 'g2'
    pass_length_to_validator = True  # production accounts for, then rejects incomplete output

    def __init__(self, engine, delegate, audit, expected):
        super().__init__(engine, delegate, audit)
        self.expected = expected
        self.prepared = None

    def charge(self, kind):
        require(self.index in ORDER, 'Unapproved workflow')
        original.charge(self.engine, self.index, kind, namespace='gp2', ceiling=13)

    def prepare(self, system, context, domain, slot):
        if self.blocked or self.stopped or slot not in (domain + ':0', 'synthesis'):
            raise RuntimeError('No further model turns')
        name, ticker, cap, prompt = CASES[self.index]
        calls = [c for c in self.audit['calls'] if c['workflow'] == name]
        self.stopped = True
        require(self.index in ORDER and len(calls) < cap and all(c['slot'] != slot for c in calls),
                'Unapproved slot')
        if slot == 'synthesis':
            require(cap > 1 and context['question'] == prompt and context['findings']
                    and all(f['company'] == ticker and f['domain'] in ROUTES[self.index]
                            for f in context['findings']), 'Unexpected synthesis')
            signature = digest([system, prompt, context['mode']])
        else:
            rows = context['evidence']
            require(context['companies'] == [ticker] and context['objective'] == prompt
                    and context['domain'] == domain and domain in ROUTES[self.index]
                    and 0 < len(rows) <= 16 and all(e['company'] == ticker and e['domain'] == domain
                    and e['allowed'] for e in rows), 'Unexpected compact evidence')
            signature = digest([system, context])
        key = name + '/' + slot
        self.audit['signatures'][key] = signature
        if self.expected is not None:
            require(self.expected.get(key) == signature, 'Prompt or evidence drift')
            if name == 'comprehensive' and calls:
                time.sleep(16)
        require(identity(self.engine, self.audit['target']) == self.audit['sources'], 'Source drift')
        self.prepared = (slot, system, json.dumps(context, sort_keys=True, default=str))
        self.stopped = False
        return system, context

    def handle_request(self, request):
        self.stopped = True
        slot, system, payload = self.prepared
        self.prepared = None
        body = json.loads(request.content)
        require(self.pending and self.pending['slot'] == slot and body.get('model') == MODEL
                and body.get('response_format') == {'type': 'json_object'}
                and body.get('max_tokens', body.get('max_completion_tokens')) == 2000
                and body.get('n', 1) == 1 and body.get('temperature') in (0, 1e-8)
                and body['messages'] == [{'role': 'system', 'content': system},
                                         {'role': 'user', 'content': payload}], 'Unexpected POST')
        self.stopped = False
        response = super().handle_request(request)
        usage = self.audit['calls'][-1].get('usage') or {}
        if not (0 < usage.get('total_tokens', 0) and 0 <= usage.get('completion_tokens', -1) <= 2000):
            self.stopped = True
            raise RuntimeError('Ambiguous usage')
        return response


def simulate(request):
    body = json.loads(request.content)
    context = json.loads(body['messages'][1]['content'])
    if 'evidence' in context:
        selections = []
        for row in context['evidence']:
            if row['metric'] == 'reported_event':
                continue
            selections.append(dict(company=row['company'], evidence_id=row['id'],
                                   interpretation=row['allowed'][0]))
            if len(selections) == 2:
                break
        answer = dict(findings=selections, tool_calls=[])
    else:
        answer = dict(finding_ids=[f['id'] for f in context['findings']])
    return httpx.Response(200, json=dict(
        id='offline', model=MODEL, object='chat.completion', created=12345,
        choices=[dict(index=0, message=dict(role='assistant', content=json.dumps(answer)),
                      finish_reason='stop')],
        usage=dict(prompt_tokens=21, completion_tokens=23, total_tokens=44)))


def repeat(engine, guard, result, limits, output):
    guard.blocked = True
    before = counters(engine)
    repeated = cp.execute(engine, question(3), limits=limits, schema=SCHEMA)
    output.with_suffix('.repeat.json').write_text(repeated.model_dump_json(indent=2))
    after = counters(engine)
    guard.audit['repeat'] = dict(
        id=repeated.research_id, hit=repeated.cache_hit, status=repeated.status,
        matched=(result.request == repeated.request and result.analysts == repeated.analysts
                 and result.report == repeated.report and result.evidence == repeated.evidence
                 and result.filing_snapshot == repeated.filing_snapshot
                 and key_for(result) == key_for(repeated) and original.ai_summary.GROQ_MODEL == MODEL),
        calls=repeated.usage.llm_calls, transport_delta=after['gp2:http'] - before['gp2:http'],
        unchanged=after == before)


def exercise(engine, guard, output):
    audit = guard.audit
    for index in ORDER:
        name, ticker, cap, _ = CASES[index]
        guard.index = index
        limits = Limits(llm_calls=cap, news_calls=0, steps=32, seconds=120, agent_seconds=60)
        identifier = str(uuid4())
        before = len(audit['calls'])
        result = cp.execute(engine, question(index), thread_id=identifier, limits=limits, schema=SCHEMA)
        with output.with_suffix('.' + name + '.json').open('x') as f:
            f.write(result.model_dump_json(indent=2))
        calls = audit['calls'][before:]
        info = dict(name=name, id=identifier, status=result.status, usage=result.usage.model_dump(),
                    generation=result.generation_mode, seconds=result.elapsed_ms / 1000,
                    key=key_for(result), evidence=digest([e.model_dump(mode='json') for e in result.evidence]))
        audit['workflows'].append(info)
        output.write_text(json.dumps(audit, indent=2, default=str))
        print(name, result.status, [c.get('input_chars') for c in calls], flush=True)
        require(not guard.stopped and not guard.pending and not result.cache_hit and
                0 < len(calls) == result.usage.llm_calls <= cap and not result.usage.news_calls
                and result.plan.companies == [ticker] and result.analysis_cutoff == CUTOFF
                and all(c.get('status') == 200 and c['model'] == MODEL for c in calls),
                'Stopped or ambiguous dispatch')
        ledger = counters(engine)
        require(ledger['gp2:http'] == ledger['gp2:logical'] == len(audit['calls'])
                == sum(v for k, v in ledger.items() if k.startswith('g2ld:'))
                and sum(v for k, v in ledger.items() if k.startswith('g2td:'))
                == sum(c['usage']['total_tokens'] for c in audit['calls']), 'Accounting mismatch')
        if index == 3:
            require(result.filing_snapshot['corpus_version'] == CORPUS, 'Filing drift')
            if (result.status == 'completed' and result.generation_mode == 'groq_selected_server_rendered'
                    and result.report['origin'] == 'groq_selected_server_rendered'):
                repeat(engine, guard, result, limits, output)
        elif guard.expected is not None:
            time.sleep(60 if index in (4, 6) else 30)
    require(identity(engine, audit['target']) == audit['sources'], 'Source drift')
    if guard.expected is None:
        check_rehearsal(audit)
    audit['finished'] = True


def check_rehearsal(audit):
    require(audit['target'] == DRY and len(audit['calls']) == len(audit['signatures']) == 13
            and audit['repeat']['hit'] and audit['repeat']['matched'] and audit['repeat']['unchanged']
            and not audit['repeat']['calls'], 'Incomplete rehearsal')


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--simulate', action='store_true')
    mode.add_argument('--approved-followup', action='store_true')
    dry = parser.parse_args().simulate
    target = DRY if dry else LIVE
    root = Path(os.environ['ROOT'])
    rehearsal = root / 'groq-v2-dry3.json'
    output = rehearsal if dry else root / 'groq-v2.json'
    require(os.getenv('DATA_MODE') == 'stored' and os.getenv('DEPLOYMENT_MODE') == 'local'
            and original.ai_summary.GROQ_MODEL == MODEL and cp.enabled()
            and os.getenv('HF_HUB_OFFLINE') == '1' and os.getenv('PYTHON_DOTENV_DISABLED') == '1',
            'Unexpected configuration')
    sys.addaudithook(original.offline_except_dispatch)
    engine = create_engine(os.environ['DATABASE_URL'])
    require(engine.url.database == target, 'Wrong database')
    with exclusive(engine, 'groq-followup') as c:
        require(c is not None and not counters(engine), 'Busy or previously consumed')
        sources = identity(engine, target)
        expected = None
        if not dry:
            prior = json.loads(rehearsal.read_text())
            check_rehearsal(prior)
            require(prior['finished'] and prior['sources'] == sources, 'Rehearsal mismatch')
            expected = prior['signatures']
        for i in ORDER:
            plan = supervisor.plan(engine, question(i))
            require(plan.route == 'workflow' and tuple(plan.domains) == ROUTES[i]
                    and plan.companies == [CASES[i][1]], 'Unexpected route')
        audit = dict(model=MODEL, target=target, sources=sources, cutoff=CUTOFF.isoformat(),
                     calls=[], workflows=[], signatures={})
        output.touch(mode=0o600, exist_ok=False)
        cp.setup(engine, schema=SCHEMA)
        with (httpx.MockTransport(simulate) if dry else httpx.HTTPTransport(retries=0, trust_env=False)) as delegate:
            guard = Followup(engine, delegate, audit, expected)
            token = provider.pilot_transport.set(guard)
            try:
                require(provider.enabled(), 'Disabled model')
                exercise(engine, guard, output)
            finally:
                provider.pilot_transport.reset(token)
                audit['ledger'] = counters(engine)
                output.write_text(json.dumps(audit, indent=2, default=str))


if __name__ == '__main__':
    main()
