"""Constrained explicit examples; ambiguous thresholds require request-owned filters."""
import re
from backend.screening import ScreenRequest, search


def parse(question):
    q=question.strip().lower().rstrip('?.')
    conditions=None
    if q=='which monitored companies have positive revenue growth and operating margins above 15%':
        conditions=[dict(metric='fundamental.revenue_growth_yoy',op='gt',value=0),dict(metric='fundamental.operating_margin',op='gt',value=15)]
    elif q in ('which monitored stocks are above their 200-day moving average','which monitored stocks are above their 200-day sma'):
        conditions=[dict(metric='technical.above_sma_200',op='eq',value=True)]
    else:
        match=re.fullmatch(r'find monitored companies with rsi below (\d+(?:\.\d+)?)',q)
        if match:conditions=[dict(metric='technical.rsi_14',op='lt',value=float(match[1]))]
    return ScreenRequest(groups=[{'conditions':conditions}],columns=[c['metric'] for c in conditions]) if conditions else None


def answer(engine,request):
    spec=request.screening or parse(request.question)
    if spec is None and not re.search(r'\bscreen(?:ing)?\b|\bfind (?:monitored )?(?:stocks|companies)\b|which (?:monitored )?(?:companies|stocks).*(?:growth|cash flow|p/e|moving average|rsi)',request.question,re.I):return None
    base=dict(date='',summary='',llm_source='rule',model='deterministic-screen',stale=True,signals=[],
        answer_kind='screening',tools_used=['deterministic_screening'],analysis_cutoff=None)
    if spec is None:
        return {**base,'answer':'Supply explicit screening filters in the Stock Screener. Specify a numeric threshold for terms such as relatively low P/E; no threshold or universe will be invented.'}
    if request.market_mode=='strict':
        spec=spec.model_copy(update={'market_mode':'strict'})
    if request.cutoff:
        if spec.cutoff and spec.cutoff!=request.cutoff:
            from fastapi import HTTPException
            raise HTTPException(422,'Screening and question cutoffs must agree')
        spec=spec.model_copy(update={'cutoff':request.cutoff})
    from backend.screening_api import execute
    data=execute(search,spec)
    names=', '.join(r['ticker'] for r in data['rows']) or 'None on this page'
    return {**base,'date':data['analysis_cutoff'][:10],'analysis_cutoff':data['analysis_cutoff'],
        'screening_context':data,'answer':f"{data['total_matches']} of {data['total_candidates']} candidates matched. {names}. Inspect per-condition values, missing data, dates and sources in screening_context. Matches identify research candidates, not recommended purchases."}
