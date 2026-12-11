"""Immutable excerpt versions; no article scraping or implicit historical backfill."""
from datetime import datetime,timedelta,timezone
from difflib import SequenceMatcher
import re
from threading import Lock
from sqlalchemy import select,func,text
from backend import news
from backend.models import NewsObservation
from backend.news_cache import digest
from backend.financial_data import utc

VERSION='news-excerpt-observation-v1'
_lock=Lock()
MAX_COMPANY=50000
MAX_TOTAL=200000
CATEGORIES={'Company event':'company_reporting','Company coverage':'company_reporting',
    'Market context':'market_context','Holdings report':'holdings_report','Opinion / comparison':'opinion_comparison'}


def normalize(value):return ' '.join(re.findall(r'[a-z0-9]+',value.lower()))


def record(engine,ticker,articles,*,observed_at=None,synthetic=False):
    """Record at most 20 already-retrieved candidates, preserving existing relevance checks.

    Capacity refuses new observations instead of deleting historical evidence.
    Content edits create new versions with a new availability time.
    """
    import os
    now=observed_at or datetime.now(timezone.utc)
    if now.tzinfo is None:raise ValueError('Aware observation timestamp required')
    if synthetic and (os.getenv('DATA_MODE')!='demo' or ticker!='DEMO'):
        raise ValueError('Fictional news is DEMO-only in offline mode')
    if not 0<=len(articles)<=20:raise ValueError('At most twenty observations per batch')
    added=[];rejected=0;table=NewsObservation.__table__
    with _lock,engine.begin() as connection:
        if engine.dialect.name=='postgresql':connection.execute(text('SELECT pg_advisory_xact_lock(71490331)'))
        total=connection.scalar(select(func.count()).select_from(table))
        count=connection.scalar(select(func.count()).select_from(table).where(table.c.ticker==ticker))
        for article in articles:
            url=news.safe_url(article.get('url'));title=str(article.get('title') or '')[:300].strip()
            excerpt=str(article.get('content') or '')[:1500].strip()
            published=news.publication_time(article.get('published_date'))
            relevance=news.article_relevance(ticker,title,excerpt)
            if not url or len(url)>1024 or not title or not published or published>now or not news.is_article(url,title) or not relevance['priority']:
                rejected+=1;continue
            content_hash=digest([title,excerpt]);identity=digest([VERSION,ticker,url,content_hash])
            if connection.scalar(select(table.c.id).where(table.c.id==identity)):continue
            if count>=MAX_COMPANY or total>=MAX_TOTAL:
                return {'status':'capacity','added':added,'rejected':rejected,'reason':'Historical storage cap reached; no retained observation was deleted.'}
            group=digest([ticker,normalize(title)])
            # Cross-publisher exact/near-identical headline clusters are conservative
            # heuristics, not established event identities or independent sources.
            nearby=connection.execute(select(table.c.title,table.c.event_group,table.c.canonical_url,table.c.content_hash).where(
                table.c.ticker==ticker,table.c.published_at>=published-timedelta(hours=48),
                table.c.published_at<=published+timedelta(hours=48)).order_by(table.c.first_observed_at,table.c.id).limit(200)).mappings().all()
            for previous in nearby:
                a,b=normalize(title),normalize(previous['title'])
                if previous['canonical_url']==url or previous['content_hash']==content_hash or a==b or (
                    len(a.split())>=8 and len(b.split())>=8 and SequenceMatcher(None,a,b,autojunk=False).ratio()>=.92):
                    group=previous['event_group'];break
            companies=[ticker]
            for other in news.company_context.get():
                if other!=ticker and re.search(news.company_pattern(other),title+' '+excerpt,re.I):companies.append(other)
            category=CATEGORIES.get(relevance['coverage'],'company_reporting')
            if re.search(r'\banalyst\b|\bupgrade\w*\b|\bdowngrade\w*\b',title,re.I):category='analyst_opinion'
            if re.search(r'\bcould\b|\bmay\b|\brumou?r\b|\bspeculat',title,re.I):category='speculative'
            row=dict(id=identity,ticker=ticker,canonical_url=url,publisher=news.urlsplit(url).netloc[:240],
                title=title,excerpt=excerpt,companies=sorted(companies),published_at=published,first_observed_at=now,retrieved_at=now,
                content_hash=content_hash,event_group=group,category=category,
                provenance={'version':VERSION,'retrieval_provider':str(article.get('retrieval_provider','unknown'))[:40],
                    'coverage':relevance['coverage'],'text_basis':'available headline and provider excerpt only',
                    'retrospective_collection':published<now-timedelta(days=1)},synthetic=synthetic)
            connection.execute(table.insert().values(**row));added.append(identity);count+=1;total+=1
    return {'status':'ok','added':added,'rejected':rejected}


def rows(engine,tickers,*,start,cutoff,strict=True,limit=1000,synthetic=False):
    if not 1<=len(tickers)<=4 or not 1<=limit<=2000 or cutoff.tzinfo is None or start.tzinfo is None or start>cutoff:
        raise ValueError('Bounded aware news query required')
    table=NewsObservation.__table__
    query=select(table).where(table.c.ticker.in_(tickers),table.c.synthetic==synthetic,
        table.c.published_at>=start,table.c.published_at<=cutoff)
    if strict:query=query.where(table.c.first_observed_at<=cutoff)
    with engine.connect() as connection:
        found=[dict(row) for row in connection.execute(query.order_by(table.c.published_at,table.c.first_observed_at,table.c.id).limit(limit+1)).mappings()]
    for row in found:
        for key in ('published_at','first_observed_at','retrieved_at'):row[key]=utc(row[key])
    return {'rows':found[:limit],'truncated':len(found)>limit,'strict':strict}
