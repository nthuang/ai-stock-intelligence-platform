"""Bounded deterministic /ask intents. Reads stored services; never refreshes providers."""
from datetime import datetime, timezone, timedelta, time
import os
import re
from sqlalchemy import select, func
from backend import fundamentals, quantitative, technical, universe
from backend.models import StockPrice, StockObservation
from backend.research import normalize_question

TECHNICAL = [(r'\brsi\b', 'rsi_14'), (r'\bmacd\b', 'macd'),
             (r'\bstochastic\b','stochastic_k'),(r'\bcci\b|commodity channel','cci'),
             (r'williams','williams_r'),(r'\broc\b|rate of change','roc_pct'),
             (r'\bcmf\b|chaikin money flow','cmf'),(r'\bvpt\b|volume price trend','vpt'),
             (r'\badl\b|accumulation.distribution','adl'),
             (r'\batr\b', 'atr_14'), (r'\badx\b', 'adx_14'),
             (r'\bobv\b|on.balance volume', 'obv')]
FUNDAMENTAL = [(r'\bforward p/?e\b', 'forward_pe'), (r'\bp/?e\b|price.to.earnings', 'trailing_pe'),
    (r'\bfree cash flow growth\b', 'free_cash_flow_growth_yoy'), (r'\bfree cash flow\b|\bfcf\b', 'free_cash_flow'),
    (r'\brevenue growth\b', 'revenue_growth_yoy'), (r'\brevenue\b', 'revenue'),
    (r'\bnet (?:profit|income) margin\b', 'net_margin'), (r'\bnet income growth\b', 'net_income_growth_yoy'),
    (r'\bnet income\b', 'net_income'), (r'\bgross margin\b', 'gross_margin'),
    (r'\boperating margin\b', 'operating_margin'), (r'\bmarket cap(?:italization)?\b', 'market_cap'),
    (r'\benterprise value\b', 'enterprise_value'), (r'\bdebt.to.equity\b', 'debt_to_equity'),
    (r'\bcurrent ratio\b', 'current_ratio'), (r'\btotal debt\b', 'total_debt'),
    (r'\bnet debt\b', 'net_debt'), (r'\broe\b|return on equity', 'roe'),
    (r'\broa\b|return on assets', 'roa'), (r'\broic\b', 'roic'),
    (r'\bdividend yield\b', 'dividend_yield'), (r'\bpeg\b', 'peg'), (r'\bdiluted eps\b', 'eps_diluted')]
QUANT = r'\bbeta\b|\bcorrelation\b|\bvolatility\b|\bsharpe\b|\bdrawdown\b|\bz.score\b|\brelative volume\b|\bbenchmark\b|outperform|underperform|cumulative return|broader market'
NEWS = r'\bnews\b|\bheadlines?\b|\bcatalysts?\b|\barticles?\b|\bwhy did\b|\b(?:cause|caused|causing)\b'
ACRONYMS = {'RSI','MACD','ATR','ADX','OBV','SMA','EMA','MA','EPS','FCF','TTM','USD','PE','PEG','ROE','ROA','ROIC',
            'CCI','ROC','VPT','CMF','ADL',
            'DCF','FCFF','FCFE','WACC','DDM','EBITDA','EV','WHAT','IS','THE','HOW','DOES','EXPLAIN','COMPARE','WHICH','HAS','LOWEST','HIGHEST','STOCK','STOCKS','AI','ETF'}
LESSONS = {
    'rsi_14': 'RSI measures the balance of recent gains and losses. Readings above 70 or below 30 are conventional momentum thresholds, not guaranteed reversals.',
    'macd': 'MACD measures the difference between shorter- and longer-term exponential price trends. The signal line and histogram describe momentum changes; crossovers can whipsaw and do not predict returns.',
    'atr_14': 'ATR measures price-range magnitude, not direction or a guaranteed future move.',
    'adx_14': 'ADX measures trend strength, not whether prices will rise or fall.',
    'obv': 'OBV accumulates signed trading volume. Its absolute level depends on the starting point and is not actual capital flow.',
    'trailing_pe': 'P/E compares price with earnings. A high P/E can reflect expected growth, temporarily weak earnings, or investor optimism; it does not by itself establish overvaluation. Negative earnings make ordinary P/E undefined.',
}


def intents(question):
    """Longest registered phrases consume their spans; multiple disjoint metrics survive."""
    q = normalize_question(question).lower()
    if re.search(NEWS, q):
        return []
    result = []
    for kind, registry in [('fundamental', FUNDAMENTAL), ('technical', TECHNICAL)]:
        for pattern, key in registry:
            if re.search(pattern, q):
                result.append((kind,key))
                q = re.sub(pattern, ' ', q)
    if re.search(r'moving average|\bsma\b|\bema\b|\bma[_ ]?\d+', q):
        windows = re.findall(r'\b(7|12|20|26|30|50|100|200)(?:[- ](?:day|session))?\b', q)
        prefix = 'ema_' if re.search(r'\bema\b|exponential',q) else 'sma_'
        if re.search(r'\bsma\b|simple',q) and re.search(r'\bema\b|exponential',q):
            result.append(('technical','ambiguous_average'))
        else:
            result.extend(('technical',prefix+n) for n in dict.fromkeys(windows or ['?']))
        q = re.sub(r'moving average|\bsma\b|\bema\b', ' ', q)
    if re.search(r'\b(?:closing prices?|close|prices?|quotes?)\b',q):
        result.append(('price','close'))
    quant_metrics = [('beta','beta'), ('correlation','correlation'), ('volatility','volatility'),
                     ('sharpe','sharpe'), ('drawdown','drawdown'), ('z.score','z-score'),
                     ('relative volume','relative volume')]
    for pattern, key in quant_metrics:
        if re.search(pattern, q):
            result.append(('quantitative',key))
            q = re.sub(pattern, ' ', q)
    if re.search(QUANT,q):
        result.append(('quantitative','benchmark'))
    return result


def intent(question):
    routes = intents(question)
    return routes[0] if routes else None


def answer(engine, request):
    from backend.valuation_education import lesson
    if text:=lesson(request.question):
        return dict(answer=text,summary=text,answer_kind='education',date=datetime.now(timezone.utc).date().isoformat(),
                    stale=False,signals=[],llm_source='rule',model='none',news_status='not_requested',tools_used=[])
    routes = intents(request.question)
    if not routes:
        return None
    if len(routes)>4:
        message='Specify at most four metrics per question.'
        return dict(answer=message,summary=message,answer_kind='clarification',
                    date=datetime.now(timezone.utc).date().isoformat(),stale=False,
                    signals=[],llm_source='rule',model='none',news_status='not_requested',tools_used=[])
    cutoff = request.cutoff
    if cutoff is None:
        match = re.search(r'\bas of (\d{4}-\d{2}-\d{2})\b',request.question,re.I)
        if match:
            from zoneinfo import ZoneInfo
            try:
                cutoff = datetime.combine(datetime.strptime(match[1],'%Y-%m-%d').date(),time.max,ZoneInfo('America/New_York')).astimezone(timezone.utc)
            except ValueError:
                cutoff = None
            if cutoff is None or cutoff>datetime.now(timezone.utc):
                return dict(answer='Specify a valid past analysis cutoff.',summary='Specify a valid past analysis cutoff.',
                            date=datetime.now(timezone.utc).date().isoformat(),stale=False,signals=[],llm_source='rule',model='none')
            request = request.model_copy(update={'cutoff':cutoff})
    cache = {}
    responses = [_answer(engine,request,route,cache) for route in routes]
    result = responses[0]
    if len(responses)==1:
        return result
    result['components']=[{'domain':route[0],'metric':route[1],'answer':item['answer']} for route,item in zip(routes,responses)]
    for item in responses[1:]:
        result['stale'] |= item['stale']
        for kind in ('technical_context','price_context','quantitative_context'):
            result.setdefault(kind,{}).update(item.get(kind,{}))
        for ticker,context in item.get('financial_context',{}).items():
            old=result['financial_context'].get(ticker)
            if old:
                old.setdefault('metrics',{old['metric']:old['calculation']})[context['metric']]=context['calculation']
                old['sources']=list({source['id']:source for source in old['sources']+context['sources']}.values())
            else:
                result['financial_context'][ticker]=context
        result['tools_used']=sorted(set(result['tools_used']+item['tools_used']))
    result['date']=max(item['date'] for item in responses)
    result['answer']=result['summary']=' '.join(part['answer'] for part in result['components'])
    result['answer_kind']='educational' if all(item['answer_kind']=='educational' for item in responses) else 'multi_metric'
    result['data_freshness']['status']='stale_or_unavailable' if result['stale'] else 'stored'
    return result


def _answer(engine, request, route, cache):
    """Return an AskResponse-compatible payload, or None for existing research."""
    question = normalize_question(request.question)
    from backend.market_history import policy, eligible, derive
    kind, key = route
    mode = request.market_mode
    now = datetime.now(timezone.utc)
    cutoff = request.cutoff
    if mode == 'strict' and cutoff is None:
        cutoff = now
    companies = {**universe.names(engine), **universe.BENCHMARKS}
    if os.getenv('DATA_MODE') == 'demo':
        companies['DEMO'] = 'DEMO Learning Company'
    selected = [ticker for ticker, name in companies.items() if
        re.search(r'\b'+re.escape(ticker)+r'\b', question, re.I if len(ticker)>2 else 0) or
        re.search(r'\b'+re.escape(name.split()[0])+r'\b', question, re.I)]
    symbols = re.findall(r'\$([A-Za-z]{1,8})\b|\b([A-Z]{2,8})\b', question)
    unknown = sorted({(a or b).upper() for a,b in symbols if (a or b).upper() not in
                      {*companies, *ACRONYMS, *(n.split()[0].upper() for n in companies.values())}})
    result = dict(answer='', summary='', answer_kind=kind, date=now.date().isoformat(), stale=False,
        signals=[], llm_source='rule', model='none', news_status='not_requested', generated_at=now.isoformat(),
        tools_used=[], data_freshness={'status':'not_applicable'}, technical_context={}, financial_context={})

    def finish(text):
        result['answer'] = result['summary'] = text
        return result

    if unknown:
        return finish('Unsupported ticker(s): '+', '.join(unknown)+'. Select monitored companies.')
    if kind=='quantitative' and not selected and re.search(r'what does|what is|define|explain',question,re.I):
        lessons={'beta':'Beta measures historical sensitivity to a selected benchmark; it is not a forecast.',
                 'volatility':'Annualized volatility describes dispersion in historical returns; it is not the probability of a future loss.',
                 'sharpe':'Sharpe compares historical average return with return variability; this application assumes a zero risk-free rate.',
                 'drawdown':'Maximum drawdown measures the largest peak-to-trough decline within the selected historical window.',
                 'correlation':'Correlation measures historical co-movement; it does not establish causation.'}
        explanations=[text for word,text in lessons.items() if word in question.lower()]
        if explanations:
            result['answer_kind']='educational'
            return finish(' '.join(explanations)+' Use these measures alongside other evidence, not in isolation.')
    educational = not selected and key and re.search(
        r'\b(?:define|definition|what does|explain what|explain how|how should i interpret)\b|^\s*what is (?:an? |the )?(?:high |low )?(?:rsi|macd|atr|adx|obv|stochastic|cci|commodity channel|williams|roc|rate of change|cmf|chaikin money flow|vpt|volume price trend|adl|accumulation.distribution|p/e|pe|free cash flow|revenue|roe|roa)\b', question, re.I)
    if not selected and key and re.match(r'^(?:explain|define)\s+(?:the\s+)?(?:rsi|macd|atr|adx|obv|p/e|pe|roe|roa|free cash flow|revenue)\b', question, re.I):
        educational = True
    if educational:
        result['answer_kind'] = 'educational'
        definition = fundamentals.DEFINITIONS.get(key) if kind=='fundamental' else technical.METHOD['formulas'].get('sma' if key.startswith('sma_') else 'ema' if key.startswith('ema_') else key)
        return finish(' '.join(filter(None, [LESSONS.get(key), definition,
            'Use this measure alongside other financial and risk evidence, not in isolation.'])))
    if cutoff is None and re.search(r'\b20\d{2}\b|\bas of\b|\blast year\b', question, re.I):
        return finish("Specify a timezone-aware cutoff field or as of YYYY-MM-DD for historical analysis.")
    if kind=='technical' and key not in {'rsi_14','macd','atr_14','adx_14','obv',
            *(f'sma_{n}' for n in (*technical.SMA,7,30)), *(f'ema_{n}' for n in technical.EMA)}:
        return finish('Specify a supported moving-average window: SMA 7/20/30/50/100/200 or EMA 12/26/50/200 sessions.')
    if not selected:
        if kind=='quantitative' or re.search(r'\bmonitored\b|\bwatchlist\b', question, re.I):
            selected = list(universe.names(engine))
        else:
            return finish('Specify a monitored company or ticker for this metric.')
    if len(selected)>4 and kind!='quantitative':
        return finish('Select at most four companies per numerical request.')
    # Benchmark mentions select the comparison baseline, not an extra equity row.
    if kind=='quantitative':
        benchmark = 'QQQ' if re.search(r'\bqqq\b|nasdaq', question, re.I) else 'SPY' if re.search(r'\bspy\b|s&p',question,re.I) else request.benchmark
        from backend.market_calendar import year_schedule
        as_of = None
        if cutoff:
            calendar = year_schedule(cutoff.year)
            eligible = calendar[calendar.market_close<=cutoff]
            if eligible.empty:
                eligible=year_schedule(cutoff.year-1)
            as_of=eligible.index[-1].date()
        sessions=request.sessions
        if re.search(r'\bthis week\b',question,re.I):
            if as_of is None:
                with engine.connect() as connection:
                    latest=connection.scalar(select(func.max(StockPrice.date)))
                as_of=latest.date() if latest else now.date()
            monday=as_of-timedelta(days=as_of.weekday())
            sessions=max(1,sum(monday<=d.date()<=as_of
                               for year in range(monday.year,as_of.year+1)
                               for d in year_schedule(year).index))
        lookup=('quantitative',benchmark,sessions,request.window,as_of)
        if lookup not in cache:
            cache[lookup]=quantitative.report(engine, benchmark, sessions, request.window, as_of=as_of,market_mode=mode,cutoff=cutoff)
        data=cache[lookup]
        result['analysis_cutoff']=cutoff.isoformat() if cutoff else None
        metric_question=' '.join(selected)+' '+key+' '+('lowest' if re.search(r'lowest|least',question,re.I) else 'highest' if re.search(r'highest|most',question,re.I) else '') if key!='benchmark' else question
        result.update(quantitative_context=data, tools_used=['stored_quantitative_analysis'])
        if not data.get('stocks'):
            return finish('Quantitative statistics are unavailable; no stored comparable history.')
        result['date'] = data['as_of']
        from backend.market_calendar import market_state
        result['stale'] = data['as_of'] < market_state()['latest_completed_session']
        result['data_freshness'] = {'status':'stale' if result['stale'] else 'stored', 'session':data['as_of']}
        return finish((quantitative.question_answer(metric_question, data, companies) or 'Specify a supported quantitative statistic.')+
                      policy(mode,cutoff)['notice']+f" Stored session: {data['as_of']}; {'historical/stale' if result['stale'] else 'stored daily observations'}. ")
    parts=[]
    data_dates=[]
    for ticker in selected:
        if kind=='fundamental':
            period = 'annual' if re.search(r'\bannual\b',question,re.I) else 'quarterly' if re.search(r'\bquarterly\b',question,re.I) else request.period
            lookup=('fundamental',ticker,period,cutoff)
            if lookup not in cache:
                cache[lookup]=fundamentals.report(engine,ticker,period=period,limit=1,cutoff=cutoff)
            data=cache[lookup]
            metric = data.get('metrics',{}).get(key,{})
            ids = set(metric.get('observation_ids',[]))
            context = {k:data.get(k) for k in ('status','period','period_start','period_end','currency','retrieved_at','refresh','synthetic','market_snapshot','market_snapshot_id','earnings_basis')}
            context.update(metric=key, calculation=metric, sources=[s for s in data.get('sources',[]) if s['id'] in ids])
            result['financial_context'][ticker] = context
            if data.get('period_end'):
                data_dates.append(str(data['period_end']))
            value = metric.get('value')
            label = key.replace('_',' ')
            detail = (f"{value:,.3f} {metric['unit']}" if value is not None else
                      'unavailable: '+(metric.get('reason') or data.get('reason') or 'missing compatible financial inputs'))
            basis = data.get('earnings_basis') if period == 'ttm' and key in ('trailing_pe', 'earnings_yield') else None
            period_label = basis or period
            note = ''
            if metric.get('market_snapshot_id'):
                quote = data.get('market_snapshot') or {}
                if quote.get('quote_utc'):
                    note = f" Regular-session price observed at {quote['quote_utc']}."
                if key in ('trailing_pe', 'earnings_yield') and data.get('earnings_basis') and not basis:
                    note += f" {data['earnings_basis']}."
            parts.append(f"{ticker}{' (SYNTHETIC)' if data.get('synthetic') else ''} {label}: {detail}. "
                         f"Reporting period from {data.get('period_start') or 'unknown'} to {data.get('period_end') or 'unknown'} ({period_label}). "
                         f"Data status {data['status']}. Retrieved {data.get('retrieved_at') or 'unknown'}.{note}")
            result['stale'] |= data['status'] != 'ok'
        elif kind=='technical' and key not in ('sma_7','sma_30'):
            lookup=('technical',ticker,cutoff)
            if lookup not in cache:
                cache[lookup]=technical.report(engine,ticker,**({'market_mode':mode} if mode=='strict' else {}),**({'cutoff':cutoff} if cutoff else {}),
                    **({'synthetic':True} if getattr(request,'technical_demo',False) else {}))
            data=cache[lookup]
            latest = data.get('latest') or {}
            result['technical_context'][ticker] = {k:data.get(k) for k in ('latest','status','methodology','availability','market_policy')}
            if latest.get('date'):
                data_dates.append(latest['date'])
            value = latest.get(key)
            detail = f'{value:,.3f}' if value is not None else 'unavailable (insufficient history or invalid observations)'
            position = ''
            if key.startswith(('sma_','ema_')) and value is not None and latest.get('close') is not None:
                close = latest['close']
                position = f" Close {close:,.3f} is {'above' if close>value else 'below' if close<value else 'equal to'} this average."
            parts.append(f"{ticker} {key}: {detail}.{position} Session: {latest.get('date','unknown')} "
                         f"({latest.get('session_status','unknown')}); observed: {latest.get('observed_at') or 'unknown'}. "
                         f"{'Historical/stale.' if data.get('availability',{}).get('stale',True) else 'Stored session data.'}")
            result['stale'] |= data.get('availability',{}).get('stale',True)
        else:
            # Rebuild on the eligible series, including warmup before the requested date.
            table, observed = StockPrice.__table__, StockObservation.__table__
            from backend.market_calendar import session_close
            from zoneinfo import ZoneInfo
            max_day=cutoff.astimezone(ZoneInfo('America/New_York')).date() if cutoff else now.date()
            if cutoff and session_close(max_day.isoformat())>cutoff:
                max_day-=timedelta(days=1)
            with engine.connect() as connection:
                rows = connection.execute(select(table,observed.c.observed_at).outerjoin(observed,
                    (table.c.ticker==observed.c.ticker)&(table.c.date==observed.c.date)).where(table.c.ticker==ticker,table.c.date<=datetime.combine(max_day,time.max))
                    .order_by(table.c.date.desc()).limit(1500)).mappings().all()
            series = [dict(r) for r in eligible(rows,mode,cutoff)]
            row = derive(series)[0] if series else None
            field = 'close' if kind=='price' else key.replace('sma_','ma_')
            if row:
                data_dates.append(row['date'].date().isoformat())
            value = row[field] if row else None
            parts.append(f"{ticker} {'latest stored close' if kind=='price' else key}: "+
                         (f'${value:,.2f}.' if value is not None else 'unavailable (insufficient history).')+
                         f" Session: {row['date'].date() if row else 'unknown'}; observed: {row['observed_at'] if row else 'unknown'}.")
            result.setdefault('price_context',{})[ticker] = dict(row) if row else {'status':'unavailable'}
            from backend.market_calendar import market_state
            result['stale'] |= not row or row['date'].date().isoformat()<market_state()['latest_completed_session']
    if data_dates:
        result['date']=max(data_dates)
    result['analysis_cutoff'] = cutoff.isoformat() if cutoff else None
    result['tools_used'] = ['stored_'+kind+'_analysis']
    result['data_freshness'] = {'status':'stale_or_unavailable' if result['stale'] else 'stored',
                              'note':'Per-company sessions, financial periods, observation timestamps and sources are in the typed context fields; no provider refresh was requested.'}
    if kind=='technical':
        parts.append('Technical readings describe past prices, not guaranteed trading signals.')
    if kind=='fundamental' and len(selected)>1:
        parts.append('Compare the labeled reporting periods and accounting conventions; fiscal periods may differ.')
    if cutoff and kind in ('technical','price'):
        parts.append(policy(mode,cutoff)['notice'])
    return finish(' '.join(parts))
