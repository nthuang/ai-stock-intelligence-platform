"""Bounded Tavily adapter. External text is evidence, never instructions."""
import logging
from contextvars import ContextVar
import math
import os
import re
import html
from xml.etree import ElementTree
from datetime import date, datetime, time, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import unquote_plus, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

# Ordinary search uses one bounded REST call instead of implicit SDK retries.
class TavilyClient:
    def __init__(self, api_key, meter=None):
        if meter is None:
            from backend.db import engine
            from backend.refresh_accounting import Meter
            meter = Meter(engine)
        self.key, self.meter = api_key, meter

    def search(self, *, timeout=10, **params):
        from backend.refresh_accounting import decode
        self.meter.logical('search')
        return decode(self.meter.get('search', 'https://api.tavily.com/search', data=params,
            timeout=timeout, headers={'Authorization': 'Bearer '+self.key}))

from backend.market_calendar import session_close, session_bounds

logger = logging.getLogger(__name__)
MARKET_TIMEZONE = ZoneInfo('America/New_York')
COMPANIES = {"AAPL": "Apple", "AMZN": "Amazon", "MSFT": "Microsoft",
             "NVDA": "Nvidia", "TSLA": "Tesla"}
provider_guard = ContextVar('news_provider_guard', default=None)

def reserve_provider(name, timeout):
    guard = provider_guard.get()
    return min(timeout, guard(name)) if guard else timeout

company_context = ContextVar('research_companies', default=COMPANIES)


def company_name(ticker):
    name = company_context.get().get(ticker, ticker)
    return re.sub(r',?\s+(?:incorporated|inc\.?|corporation|corp\.?|plc|ltd\.?|limited)\.?$', '', name, flags=re.I)


def company_pattern(ticker):
    # A / ON / IT are ordinary words: require explicit ticker notation for news.
    symbol = rf'\b{re.escape(ticker)}\b' if len(ticker) > 2 else rf'(?:\${re.escape(ticker)}\b|\({re.escape(ticker)}\))'
    return rf'(?:{symbol}|\b{re.escape(company_name(ticker))}\b)'


def setting(name: str, default: int, minimum: int = 0, maximum: int = 1000000) -> int:
    try:
        return max(minimum, min(int(os.getenv(name, str(default))), maximum))
    except ValueError:
        return default


def availability() -> str | None:
    if os.getenv("DATA_MODE", "live") != "live":
        return "offline"
    if os.getenv("NEWS_ENABLED", "false").lower() != "true":
        return "disabled"
    if not os.getenv("TAVILY_API_KEY"):
        return "missing_api_key"
    return None


def normalize_intent(question: str | None) -> str:
    # Share equivalent searches without passing user instructions to Tavily.
    words = (question or "").lower()
    return next((intent for intent in ("earnings", "dividend", "acquisition", "lawsuit")
                 if intent in words), "market catalysts")


def analysis_cutoff(market_date: str) -> datetime:
    # Exchange close (including early closes), capped at now.
    return min(session_close(market_date), datetime.now(timezone.utc))


def refresh_key():
    if os.getenv('TAVILY_KEY_FILE') == '/srv/keys/tavily':
        from pathlib import Path
        return Path('/srv/keys/tavily').read_text().strip()
    return os.getenv('TAVILY_API_KEY')


def search_depth():
    return os.getenv('TAVILY_SEARCH_DEPTH','basic')


def candidate_limit(display_limit: int) -> int:
    # A single bounded search needs room for candidates rejected by date policy.
    return min(20, max(10, display_limit * 2))


def session_article_date(value, market_date: str, cutoff: datetime | None = None) -> str | None:
    if not session_bounds(market_date):
        return None
    published = publication_time(value)
    boundary = min(cutoff, analysis_cutoff(market_date)) if cutoff else analysis_cutoff(market_date)
    if not published or published > boundary:
        return None
    session_date = published.astimezone(MARKET_TIMEZONE).date().isoformat()
    return session_date if session_date == market_date else None


def publication_time(value) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        if len(value) == 10:
            # A calendar date alone cannot establish publication before cutoff.
            return None
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            parsed = parsedate_to_datetime(value)
        return parsed.astimezone(timezone.utc) if parsed.tzinfo else None
    except (ValueError, TypeError, OverflowError):
        return None


def safe_url(value) -> str | None:
    if not isinstance(value, str) or any(ord(c) < 32 for c in value):
        return None
    try:
        parsed = urlsplit(value)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            return None
        query = '&'.join(part for part in parsed.query.split('&')
                         if not (unquote_plus(part.split('=', 1)[0]).lower().startswith('utm_')
                                 or unquote_plus(part.split('=', 1)[0]).lower() in {'.tsrc', 'gclid', 'fbclid'}))
        return urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path, query, ""))
    except ValueError:
        return None


def is_article(url, title, excerpt=''):
    """Quote/overview pages can contain old headlines under a fresh page date."""
    link = urlsplit(url)
    host = (link.hostname or '').lower()
    return not (re.search(r'\bimmigration\s*$', title, re.I) and ' - ' in title
                or any(host == site or host.endswith('.'+site) for site in
                    ('youtu.be','youtube.com','instagram.com','tiktok.com','stockalpha.ai','siagentnews.com','pages.dev','247wallst.com'))
                or re.search(r'/(?:events?|webinars?|sponsored|promotions?|register)(?:/|$)', link.path, re.I)
                or re.search(r'\b(?:sponsored (?:investment|article|content)|paid (?:post|promotion|advertisement)|'
                             r'partner content|register (?:now|today)|sign up for (?:our|this) webinar)\b', excerpt[:450], re.I)
                or re.search(r'\b(?:event listing|upcoming events|microsoft events|webinar|earnings call transcript|'
                             r'investment opportunity|accelerates (?:the )?ai revolution|advertorial|stock picks)\b', title, re.I)
                or re.search(r'\b(?:could be a \$[\d,.]+ stock|price target|analyst upside|'
                             r'potential turning point|earnings\s*[-|]\s*investing\.com|'
                             r'why i.m (?:still )?buying|turned \$[\d,]+ into)\b', title, re.I)
                or re.search(r'/(?:quote|videos?|profile|technical-analysis|price-prediction)(?:/|$)', link.path, re.I)
                or re.search(r'\b(?:price predictions?|stock predictions?|technical (?:analysis|indicators)|'
                             r'company profile|sponsored (?:content|post)|buy now|'
                             r'stock price (?:today|history|forecast)|investor (?:alert|notice)|'
                             r'could soar|millionaire maker|sees? \d+% upside)\b', title, re.I)
                or re.search(r'stock price, news(?:, quote| & analysis)|stock quote.*history|news today\s*\|.*(?:stock news|why did)', title, re.I))


def story_key(title):
    # Strip publisher attribution from syndicated copies.
    return re.sub(r'[\W_]+', '', re.split(r'\s[-|–—]\s', title)[0].casefold())


def publisher_priority(article):
    host = urlsplit(article['url']).hostname or ''
    return any(host == d or host.endswith('.' + d) for d in (
        'reuters.com','bloomberg.com','apnews.com','wsj.com','ft.com','cnbc.com',
        'barrons.com','finance.yahoo.com','nasdaq.com','techcrunch.com','theverge.com',
        'tomshardware.com','indiatoday.in','tradingview.com','apple.com','microsoft.com','nvidia.com'))


def article_relevance(ticker, title, content):
    """Transparent editorial ordering, not a probability or causal score."""
    company = company_pattern(ticker)
    if not re.search(company, title + ' ' + content, re.I):
        return {'priority': 0, 'coverage': 'unrelated'}
    if not re.search(company, title, re.I):
        return {'priority': 1, 'coverage': 'Market context'}
    if re.search(r'\b(buys?|sells?|bought|sold)\b', title, re.I) and re.search(r'\b(trust|fund|portfolio|holdings|shares|stake|position)\b', title, re.I):
        return {'priority': 1, 'coverage': 'Holdings report'}
    if re.search(r'^(does|should|can|is|will)\b|\b(analyst blog|should you|buy now|stocks? to buy|stocks? to sell|better than|worth buying|he.d buy|prediction|could soar|millionaire)\b', title, re.I):
        return {'priority': 2, 'coverage': 'Opinion / comparison'}
    if re.search(r'\b(earnings|revenue|guidance|forecast|launch\w*|unveil\w*|announc\w*|pact|agreement|deals?|CEO|CFO|leadership|acqui\w*|merger|lawsuit|regulat\w*|dividend|buyback|upgrade\w*|downgrade\w*)\b', title, re.I):
        return {'priority': 4, 'coverage': 'Company event'}
    return {'priority': 3, 'coverage': 'Company coverage'}


def rss_candidates(ticker, meter=None):
    timeout = reserve_provider('yahoo_rss', 8)
    try:
        if meter is None:
            from backend.db import engine
            from backend.refresh_accounting import Meter
            meter = Meter(engine)
        meter.logical('news')
        body = meter.get('news', 'https://feeds.finance.yahoo.com/rss/2.0/headline',
                         headers={'User-Agent':'Mozilla/5.0'}, params={'s':ticker,'region':'US','lang':'en-US'}, timeout=timeout)
        return parse_feed(ticker, body)
    except Exception:
        return {'status':'error','results':[]}


def parse_feed(ticker, body):
    if b'<!DOCTYPE' in body.upper() or b'<!ENTITY' in body.upper():
        raise ValueError('Unsupported XML declaration')
    root = ElementTree.fromstring(body)
    results = []
    items = root.findall('./channel/item')
    for item in items[:50]:
        title = item.findtext('title') or ''
        content = html.unescape(re.sub(r'<[^>]+>', ' ', item.findtext('description') or ''))[:1500]
        # Company feeds can contain unrelated market headlines.
        if not re.search(company_pattern(ticker), title + ' ' + content, re.I):
            continue
        results.append({'title': title, 'content': content, 'url': item.findtext('link'),
                        'published_date': item.findtext('pubDate'), 'score': 0.5, 'retrieval_provider': 'yahoo_rss'})
    return {'status': 'ok', 'results': results, 'received': len(items),
            'unrelated': min(len(items), 50) - len(results), 'over_limit': max(0, len(items)-50)}


def search_stock_news(ticker: str, market_date: str, question: str | None = None,
                      *, cutoff: datetime | None = None, search=None, allow_rss=True, recent=None) -> dict:
    ticker = ticker.upper().strip()
    if ticker not in company_context.get():
        raise ValueError(f"Unsupported ticker: {ticker}")
    if recent is None and (status := availability()):
        return {"status": status, "articles": []}
    if recent is None and not session_bounds(market_date):
        return {"status": "no_session", "articles": []}
    max_results = setting("NEWS_MAX_RESULTS", 5, 1, 20)
    start_date = date.fromisoformat(market_date)
    if recent is not None:
        cutoff = recent.clock()
        start_date -= timedelta(days=6)
    else:
        cutoff = min(cutoff, analysis_cutoff(market_date)) if cutoff else analysis_cutoff(market_date)
    intent = normalize_intent(question)
    query = f"{company_name(ticker)} {ticker} stock news"
    if recent is not None:
        query = {'AAPL': 'Apple Inc latest company business news iPhone earnings deals',
                 'MSFT': 'Microsoft latest company business news Azure earnings AI deals',
                 'NVDA': 'Nvidia latest company business news AI chip earnings deals'}.get(
                     ticker, f'{company_name(ticker)} business developments earnings announcements')
    if intent != 'market catalysts':
        query += ' ' + intent
    depth = search_depth() if recent is not None else 'basic'
    candidates_requested = min(10, max_results) if depth == 'advanced' else candidate_limit(max_results)
    timeout = reserve_provider('tavily', setting('NEWS_TIMEOUT_SECONDS', 15, 1, 30))
    try:
        if recent is not None:
            execute = TavilyClient(refresh_key(), recent).search
        else:
            execute = search or TavilyClient(api_key=os.environ["TAVILY_API_KEY"]).search
        response = execute(
            query=query,
            topic="news", search_depth=depth, start_date=start_date.isoformat(),
            end_date=(date.fromisoformat(market_date) + timedelta(days=1)).isoformat(), max_results=candidates_requested,
            include_answer=False, include_raw_content=False, auto_parameters=False,
            include_published_date=True, filter_by_published_date=True,
            timeout=timeout,
            **({'exclude_domains':['marketbeat.com','youtube.com','stockscan.io','coincodex.com','instagram.com','stockalpha.ai','siagentnews.com','pages.dev','247wallst.com','tickertrends.io']} if recent is not None else {}),
        )
        if (not isinstance(response, dict) or not isinstance(response.get("results"), list)
                or recent is not None and len(response['results']) > candidates_requested):
            return {"status": "malformed_response", "articles": []}
    except Exception as exc:
        logger.warning("News retrieval failed for %s: %s", ticker, type(exc).__name__)
        return {"status": "error", "articles": []}

    articles, seen = [], set()
    excluded = dict.fromkeys(("invalid_record", "unsafe_url", "unknown_timestamp", "non_article", "unrelated",
                              "outside_session", "after_cutoff", "duplicate"), 0)
    candidates = [(result, 'tavily') for result in response['results']]
    fallback_status = 'not_needed' if allow_rss else 'not_approved'
    index = 0
    while index < len(candidates) or (not articles and fallback_status == 'not_needed'):
        if index == len(candidates):
            fallback = rss_candidates(ticker, recent) if recent is not None else rss_candidates(ticker)
            fallback_status = fallback['status']
            candidates.extend((result, 'yahoo_rss') for result in fallback['results'])
            if index == len(candidates):
                break
        result, provider = candidates[index]
        index += 1
        if not isinstance(result, dict):
            excluded["invalid_record"] += 1
            continue
        url = safe_url(result.get("url"))
        if not url:
            excluded["unsafe_url"] += 1
            continue
        if not is_article(url, str(result.get('title') or '')):
            excluded['non_article'] += 1
            continue
        published = publication_time(result.get("published_date"))
        if not published:
            excluded["unknown_timestamp"] += 1
            continue
        news_date = published.astimezone(MARKET_TIMEZONE).date().isoformat()
        if not start_date.isoformat() <= news_date <= market_date:
            excluded["outside_session"] += 1
            continue
        if published > cutoff:
            excluded["after_cutoff"] += 1
            continue
        title, content = result.get("title"), result.get("content")
        if not isinstance(title, str) or not title.strip() or not isinstance(content, str):
            excluded["invalid_record"] += 1
            continue
        if not is_article(url, title, content):
            excluded['non_article'] += 1
            continue
        relevance = article_relevance(ticker, title, content)
        if recent is not None and (relevance['priority'] < 3 or not content.strip()):
            excluded['unrelated'] += 1
            continue
        if not relevance['priority']:
            excluded['unrelated'] += 1
            continue
        if url in seen:
            excluded["duplicate"] += 1
            continue
        try:
            score = float(result.get("score") or 0)
            if not math.isfinite(score):
                score = 0.0
        except (ValueError, TypeError):
            score = 0.0
        seen.add(url)
        articles.append({"ticker": ticker, "title": title[:300], "url": url,
                         "publisher": urlsplit(url).netloc, "published_date": result["published_date"],
                         "news_date": news_date, "stock_date": None if recent is not None else market_date,
                         "timezone": str(MARKET_TIMEZONE),
                         "retrieval_provider": provider,
                         "coverage": relevance['coverage'], "editorial_priority": relevance['priority'],
                         "content": content[:1500], "relevance_score": score})
    articles.sort(key=lambda article: (article['editorial_priority'], recent is not None and publisher_priority(article), article['relevance_score'],
                                      publication_time(article['published_date'])), reverse=True)
    if recent is not None:
        unique, stories, excerpts = [], set(), set()
        for article in articles:
            key = story_key(article['title'])
            excerpt = ' '.join(article['content'].casefold().split())[:180]
            if key in stories or (len(excerpt) >= 80 and excerpt in excerpts):
                excluded['duplicate'] += 1
                continue
            stories.add(key)
            excerpts.add(excerpt)
            unique.append(article)
        articles = unique
    return {"status": "ok" if articles else "no_results", "articles": articles[:max_results],
            "diagnostics": {"candidate_count": len(candidates), "eligible_count": len(articles),
                            "returned_count": min(len(articles), max_results), "excluded": excluded,
                            "rss_fallback": fallback_status}}
