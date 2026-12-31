"""Regression guards for bounded follow-up research and prompt drift."""
import json
import time

from sqlalchemy import text

from backend.news_cache import digest
from scripts import groq_pilot as original
from scripts.groq_pilot import CASES, CORPUS, ROUTES, service

DRY = 'synthetic_followup'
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
