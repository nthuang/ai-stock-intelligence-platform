"""Bounded deterministic /ask intents. Reads stored services; never refreshes providers."""
from datetime import datetime, timezone
import os
import re
from sqlalchemy import select
from backend import fundamentals, quantitative, technical, universe
from backend.models import StockPrice, StockObservation
from backend.research import normalize_question

TECHNICAL = [(r'\brsi\b', 'rsi_14'), (r'\bmacd\b', 'macd'),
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
            'WHAT','IS','THE','HOW','DOES','EXPLAIN','COMPARE','WHICH','HAS','LOWEST','HIGHEST','STOCK','STOCKS','AI','ETF'}
LESSONS = {
    'rsi_14': 'RSI measures the balance of recent gains and losses. Readings above 70 or below 30 are conventional momentum thresholds, not guaranteed reversals.',
    'macd': 'MACD measures the difference between shorter- and longer-term exponential price trends. The signal line and histogram describe momentum changes; crossovers can whipsaw and do not predict returns.',
    'atr_14': 'ATR measures price-range magnitude, not direction or a guaranteed future move.',
    'adx_14': 'ADX measures trend strength, not whether prices will rise or fall.',
    'obv': 'OBV accumulates signed trading volume. Its absolute level depends on the starting point and is not actual capital flow.',
    'trailing_pe': 'P/E compares price with earnings. A high P/E can reflect expected growth, temporarily weak earnings, or investor optimism; it does not by itself establish overvaluation. Negative earnings make ordinary P/E undefined.',
}


def intent(question):
    q = normalize_question(question).lower()
    if re.search(NEWS, q):
        return None
    for pattern, key in FUNDAMENTAL:
        if re.search(pattern, q):
            return 'fundamental', key
    for pattern, key in TECHNICAL:
        if re.search(pattern, q):
            return 'technical', key
    if re.search(r'moving average|\bsma\b|\bema\b|\bma[_ ]?\d+', q):
        match = re.search(r'\b(7|12|20|26|30|50|100|200)(?:[- ](?:day|session))?\b', q)
        return 'technical', ('ema_' if re.search(r'\bema\b|exponential', q) else 'sma_') + (match[1] if match else '?')
    if re.search(r'\b(?:closing prices?|close|prices?|quotes?)\b', q) and not re.search(QUANT, q):
        return 'price', 'close'
    if re.search(QUANT, q):
        return 'quantitative', None
    return None


def answer(engine, request):
    """Return an AskResponse-compatible payload, or None for existing research."""
    question = normalize_question(request.question)
    route = intent(question)
    if route is None:
        return None
    kind, key = route
    now = datetime.now(timezone.utc)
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
    educational = not selected and key and re.search(
        r'\b(?:define|definition|what does|explain what|explain how)\b|^\s*what is (?:an? |the )?(?:high |low )?(?:rsi|macd|atr|adx|obv|p/e|pe|free cash flow|revenue|roe|roa)\b', question, re.I)
    if educational:
        result['answer_kind'] = 'educational'
        definition = fundamentals.DEFINITIONS.get(key) if kind=='fundamental' else technical.METHOD['formulas'].get(key)
        return finish(' '.join(filter(None, [LESSONS.get(key), definition,
            'Use this measure alongside other financial and risk evidence, not in isolation.'])))
    if re.search(r'\b20\d{2}\b|\bas of\b|\blast year\b', question, re.I):
        return finish('This question route supports latest stored values only. Use the technical or fundamental API cutoff controls for historical analysis.')
    if kind=='technical' and key not in {'rsi_14','macd','atr_14','adx_14','obv',
            *(f'sma_{n}' for n in (*technical.SMA,7,30)), *(f'ema_{n}' for n in technical.EMA)}:
        return finish('Specify a supported moving-average window: SMA 7/20/30/50/100/200 or EMA 12/26/50/200 sessions.')
    if not selected:
        if kind=='quantitative' or re.search(r'\bmonitored\b|\bwatchlist\b', question, re.I):
            selected = list(universe.names(engine))
        else:
            return finish('Specify a monitored company or ticker for this metric.')
    # Benchmark mentions select the comparison baseline, not an extra equity row.
    if kind=='quantitative':
        benchmark = 'QQQ' if re.search(r'\bqqq\b|nasdaq', question, re.I) else request.benchmark
        data = quantitative.report(engine, benchmark, request.sessions, request.window)
        result.update(quantitative_context=data, tools_used=['stored_quantitative_analysis'])
        if not data.get('stocks'):
            return finish('Quantitative statistics are unavailable; no stored comparable history.')
        result['date'] = data['as_of']
        from backend.market_calendar import market_state
        result['stale'] = data['as_of'] < market_state()['latest_completed_session']
        result['data_freshness'] = {'status':'stale' if result['stale'] else 'stored', 'session':data['as_of']}
        return finish((quantitative.question_answer(question, data, companies) or 'Specify a supported quantitative statistic.')+
                      f" Stored session: {data['as_of']}; {'historical/stale' if result['stale'] else 'stored daily observations'}. ")
    parts=[]
    for ticker in selected:
        if kind=='fundamental':
            period = 'annual' if re.search(r'\bannual\b',question,re.I) else 'quarterly' if re.search(r'\bquarterly\b',question,re.I) else 'ttm'
            data = fundamentals.report(engine,ticker,period=period,limit=1)
            metric = data.get('metrics',{}).get(key,{})
            ids = set(metric.get('observation_ids',[]))
            context = {k:data.get(k) for k in ('status','period','period_start','period_end','currency','retrieved_at','refresh','synthetic','market_snapshot','market_snapshot_id')}
            context.update(metric=key, calculation=metric, sources=[s for s in data.get('sources',[]) if s['id'] in ids])
            result['financial_context'][ticker] = context
            value = metric.get('value')
            label = key.replace('_',' ')
            detail = (f"{value:,.3f} {metric['unit']}" if value is not None else
                      'unavailable: '+(metric.get('reason') or data.get('reason') or 'missing compatible financial inputs'))
            parts.append(f"{ticker}{' (SYNTHETIC)' if data.get('synthetic') else ''} {label}: {detail}. "
                         f"Reporting period: {data.get('period_start') or 'unknown'} to {data.get('period_end') or 'unknown'} ({period}); "
                         f"data status: {data['status']}; retrieved: {data.get('retrieved_at') or 'unknown'}.")
            result['stale'] |= data['status'] != 'ok'
        elif kind=='technical' and key not in ('sma_7','sma_30'):
            data = technical.report(engine,ticker)
            latest = data.get('latest') or {}
            result['technical_context'][ticker] = {k:data.get(k) for k in ('latest','status','methodology','availability')}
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
            # Price/legacy MA fields are already calculated in stored StockPrice rows.
            table, observed = StockPrice.__table__, StockObservation.__table__
            with engine.connect() as connection:
                row = connection.execute(select(table,observed.c.observed_at).outerjoin(observed,
                    (table.c.ticker==observed.c.ticker)&(table.c.date==observed.c.date)).where(table.c.ticker==ticker)
                    .order_by(table.c.date.desc()).limit(1)).mappings().first()
            field = 'close' if kind=='price' else key.replace('sma_','ma_')
            value = row[field] if row else None
            parts.append(f"{ticker} {'latest stored close' if kind=='price' else key}: "+
                         (f'${value:,.2f}.' if value is not None else 'unavailable (insufficient history).')+
                         f" Session: {row['date'].date() if row else 'unknown'}; observed: {row['observed_at'] if row else 'unknown'}.")
            result.setdefault('price_context',{})[ticker] = dict(row) if row else {'status':'unavailable'}
            from backend.market_calendar import market_state
            result['stale'] |= not row or row['date'].date().isoformat()<market_state()['latest_completed_session']
    result['tools_used'] = ['stored_'+kind+'_analysis']
    result['data_freshness'] = {'status':'stale_or_unavailable' if result['stale'] else 'stored',
                              'note':'Per-company sessions, financial periods, observation timestamps and sources are in the typed context fields; no provider refresh was requested.'}
    if kind=='technical':
        parts.append('Technical readings describe past prices, not guaranteed trading signals.')
    if kind=='fundamental' and len(selected)>1:
        parts.append('Compare the labeled reporting periods and accounting conventions; fiscal periods may differ.')
    return finish(' '.join(parts))
