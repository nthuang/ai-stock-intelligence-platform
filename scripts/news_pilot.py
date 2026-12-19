"""One-shot private news pilot. Fixed destinations, durable pre-dispatch slots."""
from datetime import datetime, timezone
import json
import os
import httpx
from sqlalchemy import select
from backend import news, news_cache
from backend.agents.durability import ExecutionJournal
from backend.agents.state import Limits
from backend.models import NewsUsage
from backend.screening import closed_session
from backend.sentiment.observations import record
from scripts.snapshot_pilot import verify_target

QUERIES = {'AAPL': 'Apple AAPL stock news', 'MSFT': 'Microsoft MSFT stock news',
           'NVDA': 'Nvidia NVDA stock news'}
RSS = 'https://feeds.finance.yahoo.com/rss/2.0/headline'
TAVILY = 'https://api.tavily.com/search'


def now():
    return datetime.now(timezone.utc)


def usage(engine):
    with engine.connect() as c:
        return dict(c.execute(select(NewsUsage.period, NewsUsage.searches)).all())


def collect(engine, stage, audit, transport=None):
    if stage not in ('tavily', 'rss'):
        raise ValueError('Unknown stage')
    if stage == 'tavily' and news.availability():
        raise RuntimeError('Tavily unavailable')
    journal = ExecutionJournal(engine, 'approved-news-v1-' + stage)
    initial = journal.initialize(Limits(news_calls=6), now())
    if initial.news_calls:
        raise RuntimeError('Stage already reserved. No automatic replay.')
    day = closed_session(now()).isoformat()
    audit.update(day=day, attempts=[], results=[], usage_before=usage(engine))

    def send(ticker, **params):
        if ticker not in QUERIES or len(audit['attempts']) >= 3:
            raise ValueError('Unexpected dispatch')
        if stage == 'tavily':
            if (params.get('query') != QUERIES[ticker] or params.get('start_date') != day
                    or params.get('max_results') != 10 or params.get('topic') != 'news'
                    or params.get('include_raw_content') is not False):
                raise ValueError('Unexpected query')
            params.pop('timeout')
            request = ('POST', TAVILY)
            options = dict(json=params, headers={'Authorization': 'Bearer ' + os.environ['TAVILY_API_KEY']})
        else:
            request = ('GET', RSS)
            options = dict(params={'s': ticker, 'region': 'US', 'lang': 'en-US'},
                           headers={'Accept':'application/rss+xml, application/xml, text/xml',
                                    'User-Agent':'Mozilla/5.0'})
        entry = dict(ticker=ticker, status='transport_error', at=now().isoformat())
        with httpx.Client(transport=transport or httpx.HTTPTransport(retries=0), trust_env=False,
                          timeout=15 if stage == 'tavily' else 8, follow_redirects=False) as client:
            journal.reserve('news', news=True, slot=ticker + ':http')
            audit['attempts'].append(entry)
            with client.stream(*request, **options) as response:
                entry['status'] = response.status_code
                response.raise_for_status()
                body = bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body) > 512000:
                        raise ValueError('Oversize news response')
        if stage == 'rss':
            return news.parse_feed(ticker, body)
        data = json.loads(body)
        if not isinstance(data.get('results'), list) or len(data['results']) > 10:
            raise ValueError('Unexpected search response')
        return data

    for ticker in QUERIES:
        journal.reserve('news', news=True, slot=ticker + ':logical')
        if stage == 'tavily':
            result = news_cache.get_news(engine, ticker, day, search=lambda **kw: send(ticker, **kw))
            audit['results'].append(dict(ticker=ticker, **result))
            if result['status'] not in ('ok', 'no_results') or result['cache_hit']:
                raise RuntimeError('Unexpected search result')
        else:
            feed = send(ticker)
            stamp = now()
            articles = feed.pop('results')
            ids, rejected = [], 0
            for i in range(0, len(articles), 20):
                stored = record(engine, ticker, articles[i:i+20], observed_at=stamp)
                if stored['status'] != 'ok':
                    raise RuntimeError('Storage unavailable')
                ids.extend(stored['added'])
                rejected += stored['rejected']
            audit['results'].append(dict(ticker=ticker, **feed, observed=stamp.isoformat(),
                added=ids, rejected=rejected, duplicates=len(articles)-len(ids)-rejected))
    audit['usage_after'] = usage(engine)
    if stage == 'tavily':
        eligible = next((r for r in audit['results'] if r['articles']), audit['results'][0])
        cached = news_cache.get_news(engine, eligible['ticker'], day, cache_only=True)
        same = cached['articles'] == eligible['articles'] and cached.get('retrieved_at') == eligible.get('retrieved_at')
        audit['repeat'] = dict(ticker=eligible['ticker'], cache_hit=cached['cache_hit'],
                               reused_content=bool(same and cached['articles']),
                               articles=len(cached['articles']), same_payload=same)
        if not same or usage(engine) != audit['usage_after'] or not cached['cache_hit']:
            raise RuntimeError('Cache repeat mismatch')


def run_news(engine, stage, output):
    with engine.connect() as c:
        verify_target(c)
    audit = dict(stage=stage, status='incomplete')
    with output.open('x') as stream:
        os.fchmod(stream.fileno(), 0o600)
        try:
            collect(engine, stage, audit)
            audit['status'] = 'complete'
        except Exception as exc:
            audit['failure'] = type(exc).__name__
            raise RuntimeError('News stage stopped. Inspect private artifact and journal.') from None
        finally:
            json.dump(audit, stream, indent=2, default=str)
