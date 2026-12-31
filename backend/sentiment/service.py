"""Versioned classification writes and deterministic historical aggregation."""
from collections import Counter
from datetime import datetime,timedelta,timezone
import math
import re
from sqlalchemy import select
from backend.financial_data import utc
from backend.models import NewsObservation,NewsSentiment
from backend.news_cache import digest
from backend.sentiment import observations
from backend.sentiment.inference import MODEL_VERSION

VERSION='financial-text-tone-v1'
FIXTURE_VERSION='fictional-sentiment-fixture-v1'
EVENTS={
    'earnings':r'\bearnings\b|\bprofit\b|\bloss\b',
    'revenue_guidance':r'\brevenue\b|\bguidance\b|\bforecast\b',
    'product':r'\blaunch\w*\b|\bproduct\b|\bunveil\w*\b',
    'merger_acquisition':r'\bacquir\w*\b|\bmerger\b|\bacquisition\b',
    'regulation':r'\bregulat\w*\b|\bantitrust\b',
    'litigation':r'\blawsuit\b|\blitigation\b|\bsued\b',
    'management':r'\bCEO\b|\bCFO\b|\bchief executive\b',
    'capital_returns':r'\bdividend\b|\bbuyback\b|\brepurchase\b',
    'analyst_opinion':r'\bupgrade\w*\b|\bdowngrade\w*\b|\banalyst\b',
    'macroeconomic':r'\binflation\b|\binterest rates?\b|\bfederal reserve\b',
    'operational_disruption':r'\boutage\b|\bdisruption\b|\brecall\b|\bshutdown\b'}


def price_context(engine,tickers,*,start,cutoff,synthetic=False,market_mode='retrospective'):
    """Bounded stored closes; never retrieval or a causal/predictive test."""
    from backend.screening import closed_session
    from backend.models import StockPrice
    start=start.astimezone(timezone.utc);cutoff=cutoff.astimezone(timezone.utc)
    from backend.market_history import eligible, closes
    last=closed_session(cutoff);result={ticker:{} for ticker in tickers}
    if synthetic and market_mode=='strict':return result
    if synthetic:
        from backend.technical_demo import frame
        for day,row in frame().iterrows():
            if start.date()<=day.date()<=last:result.get('DEMO',{})[day.date().isoformat()]=float(row.close)
    else:
        with engine.connect() as connection:
            rows=connection.execute(closes().where(
                StockPrice.ticker.in_(tickers),StockPrice.date>=datetime.combine(start.date(),datetime.min.time()),
                StockPrice.date<=datetime.combine(last,datetime.max.time())).limit(2001)).mappings().all()
        if len(rows)>2000:return result
        for row in eligible(rows,market_mode,cutoff):
            ticker,day,close=row['ticker'],row['date'],row['close']
            if math.isfinite(close) and close>0:result[ticker][day.date().isoformat()]=float(close)
    return result


def events(text):
    return [{'category':name,'evidence_quote':match.group(0),'rule':'case-insensitive keyword match, not validated event entailment'}
        for name,pattern in EVENTS.items() if (match:=re.search(pattern,text,re.I))]


def classify(engine,model,*,limit=100,tickers=None,now=None,synthetic=False):
    if not 1<=limit<=2000:raise ValueError('Classification bound is 1..2000')
    if model.version==FIXTURE_VERSION and not synthetic:raise ValueError('Fixture outputs cannot label actual news')
    now=now or datetime.now(timezone.utc);news=NewsObservation.__table__;table=NewsSentiment.__table__
    query=select(news).where(news.c.synthetic==synthetic,news.c.first_observed_at<=now).order_by(news.c.first_observed_at,news.c.id)
    if tickers:query=query.where(news.c.ticker.in_(tickers))
    with engine.connect() as connection:
        # Fetch only unclassified observations under this exact model/methodology.
        done=select(table.c.observation_id).where(table.c.model_version==model.version,table.c.methodology_version==VERSION)
        rows=[dict(r) for r in connection.execute(query.where(~news.c.id.in_(done)).limit(limit)).mappings()]
    added=0
    from backend.sentiment.observations import _lock
    for start in range(0,len(rows),16):
        batch=rows[start:start+16];texts=[r['title']+('\n'+r['excerpt'] if r['excerpt'] else '') for r in batch]
        results=model.classify(texts)
        if len(results)!=len(batch):raise ValueError('Classifier batch count mismatch')
        with _lock,engine.begin() as connection:
            for row,text,result in zip(batch,texts,results):
                scores=result['scores']
                if set(scores)!={'negative','neutral','positive'} or any(not math.isfinite(v) or not 0<=v<=1 for v in scores.values()) or abs(sum(scores.values())-1)>1e-5:
                    raise ValueError('Invalid classifier scores')
                if result['label'] not in ('negative','neutral','positive','abstained'):raise ValueError('Invalid sentiment label')
                identity=digest([row['id'],model.version,VERSION])
                if connection.scalar(select(table.c.id).where(table.c.id==identity)):continue
                connection.execute(table.insert().values(id=identity,observation_id=row['id'],model_version=model.version,
                    methodology_version=VERSION,analyzed_text=result['analyzed_text'],input_hash=digest(text),
                    label=result['label'],scores=scores,truncated=result['truncated'],classified_at=now,
                    scope='general_text_tone',events=events(result['analyzed_text']),synthetic=synthetic));added+=1
    return {'status':'ok','classified':added,'model_version':model.version,'methodology_version':VERSION}


def report(engine,tickers,*,start,cutoff,strict=True,rolling=7,synthetic=False,model_version=None):
    if cutoff.tzinfo is None or start.tzinfo is None:raise ValueError('Aware sentiment bounds required')
    start=start.astimezone(timezone.utc);cutoff=cutoff.astimezone(timezone.utc)
    if not 1<=rolling<=30 or cutoff-start>timedelta(days=366):raise ValueError('At most 366 days and 1..30 rolling days')
    selected=observations.rows(engine,tickers,start=start,cutoff=cutoff,strict=strict,limit=2000,synthetic=synthetic)
    if selected['truncated']:
        return {'status':'query_limit','reason':'More than 2000 observations; narrow the date/company scope. No partial aggregates returned.',
            'companies':[],'articles':[],'strict':strict}
    version=model_version or (FIXTURE_VERSION if synthetic else MODEL_VERSION)
    news_rows=selected['rows'];ids=[r['id'] for r in news_rows];table=NewsSentiment.__table__
    with engine.connect() as connection:
        query=select(table).where(table.c.observation_id.in_(ids),table.c.model_version==version,table.c.methodology_version==VERSION)
        if strict:query=query.where(table.c.classified_at<=cutoff)
        classes={r['observation_id']:dict(r) for r in connection.execute(query).mappings()}
    # Latest content version per canonical URL as known at cutoff; then cluster
    # substantially duplicated publishers into one contribution per event group.
    latest={}
    for row in sorted(news_rows,key=lambda r:(r['first_observed_at'],r['id'])):latest[(row['ticker'],row['canonical_url'])]=row
    articles=[];groups=set()
    for row in sorted(latest.values(),key=lambda r:(r['first_observed_at'],r['id'])):
        item=classes.get(row['id']);key=(row['ticker'],row['event_group']);duplicate=key in groups;groups.add(key)
        articles.append({**row,'classification':item,'duplicate_coverage':duplicate,
            'attribution_warning':'General text tone, not target-company sentiment.'+(' Multiple monitored companies appear in the source.' if len(row['companies'])>1 else '')})
    clusters={}
    for article in articles:clusters.setdefault((article['ticker'],article['event_group']),[]).append(article)
    for cluster in clusters.values():
        labels={a['classification']['label'] for a in cluster if a['classification']}
        mixed=len(labels-{'abstained'})>1
        label=None if any(a['classification'] is None for a in cluster) else 'abstained' if mixed or 'abstained' in labels else next(iter(labels),None)
        for article in cluster:article.update(cluster_mixed=mixed,aggregate_label=label)
    companies=[]
    for ticker in tickers:
        days=[];day=start.date()
        while day<=cutoff.date():
            all_day=[a for a in articles if a['ticker']==ticker and a['published_at'].date()==day]
            unique=[a for a in all_day if not a['duplicate_coverage']]
            counts=Counter(a['aggregate_label'] for a in unique if a['aggregate_label'] is not None)
            total=sum(counts[label] for label in ('positive','neutral','negative'))
            signed=(counts['positive']-counts['negative'])/total if total else None
            dispersion=(sum(counts[label]*(value-signed)**2 for label,value in [('positive',1),('neutral',0),('negative',-1)])/total)**.5 if total else None
            days.append({'date':day.isoformat(),'coverage_articles':len(all_day),'unique_events':len(unique),
                'positive':counts['positive'],'neutral':counts['neutral'],'negative':counts['negative'],
                'abstained':counts['abstained'],'unclassified':sum(a['aggregate_label'] is None for a in unique),
                'mixed_events':sum(a['cluster_mixed'] for a in unique),
                'article_labels':dict(Counter(a['classification']['label'] for a in all_day if a['classification'])),
                'signed_index':signed,'dispersion':dispersion,'no_coverage':not all_day})
            day+=timedelta(days=1)
        for index,row in enumerate(days):
            window=days[max(0,index-rolling+1):index+1];n=sum(d[k] for d in window for k in ('positive','neutral','negative'))
            row['rolling_signed_index']=(sum(d['positive']-d['negative'] for d in window)/n) if n else None
            row['rolling_coverage']=sum(d['coverage_articles'] for d in window)
        covered=[a for a in articles if a['ticker']==ticker]
        latest_publication=max((a['published_at'] for a in covered),default=None)
        companies.append({'ticker':ticker,'days':days,'coverage_articles':sum(d['coverage_articles'] for d in days),
            'latest_publication':latest_publication,
            'latest_observation':max((a['first_observed_at'] for a in covered),default=None),
            'coverage_gap_days_to_cutoff':(cutoff.date()-latest_publication.date()).days if latest_publication else None,
            'unique_events':sum(d['unique_events'] for d in days),
            'index_change':days[-1]['rolling_signed_index']-days[0]['rolling_signed_index'] if days and days[-1]['rolling_signed_index'] is not None and days[0]['rolling_signed_index'] is not None else None})
    snapshot=digest([VERSION,version,strict,cutoff.isoformat(),start.isoformat(),rolling,
        [(a['id'],a['classification']['id'] if a['classification'] else None,a['duplicate_coverage']) for a in articles]])
    return {'status':'ok' if articles else 'no_coverage','model_version':version,'methodology_version':VERSION,
        'snapshot_id':snapshot,'analysis_cutoff':cutoff.isoformat(),'strict':strict,'synthetic':synthetic,
        'companies':companies,'articles':articles,'rolling_days':rolling,
        'limitations':['General English headline/excerpt tone, not calibrated probabilities or stock-return predictions.',
            'No coverage is missing, not neutral. Abstention is separate. Different model versions are never pooled.',
            'Duplicate event groups are bounded lexical heuristics, not verified independent-event identities.',
            'A duplicate cluster with conflicting known labels contributes one abstained/mixed event, never a silently selected positive or negative event. Raw article labels remain inspectable.',
            'Strict mode requires both news first-observed and classification time by cutoff.' if strict else
            'Retrospective publication-time replay may use observations/classifications collected after cutoff; not point-in-time history.']}
