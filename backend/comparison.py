"""Bounded comparisons reuse existing engines; no scores, currency conversion or providers."""
from datetime import datetime,timezone
from typing import Literal
from pydantic import Field,model_validator
from backend.valuation_schemas import Contract,Currency
from backend import fundamentals,technical,quantitative,universe
from backend.market_calendar import year_schedule
import os


from backend.market_history import MarketMode, policy


class ComparisonRequest(Contract):
    market_mode: MarketMode = 'retrospective'
    companies:list[str]=Field(min_length=2,max_length=4)
    period:Literal['annual','quarterly','ttm']='annual'
    currency:Currency='USD'
    cutoff:datetime|None=None
    benchmark:Literal['SPY','QQQ']='SPY'
    sessions:int=Field(default=21,ge=1,le=252)
    window:int=Field(default=60,ge=2,le=252)

    @model_validator(mode='after')
    def valid(self):
        if len(set(self.companies))!=len(self.companies):raise ValueError('Duplicate company')
        if self.cutoff and (self.cutoff.tzinfo is None or self.cutoff>datetime.now(timezone.utc)):
            raise ValueError('Use a timezone-aware historical cutoff')
        return self


def allowed(engine,companies):
    known=set(universe.names(engine))|({'DEMO'} if os.getenv('DATA_MODE')=='demo' else set())
    if not set(companies)<=known:raise ValueError('Select monitored companies only')


def compare(engine,request:ComparisonRequest):
    allowed(engine,request.companies)
    boundary=request.cutoff or datetime.now(timezone.utc)
    schedule=year_schedule(boundary.year)
    closed=schedule[schedule.market_close<=boundary]
    if closed.empty:
        schedule=year_schedule(boundary.year-1);closed=schedule[schedule.market_close<=boundary]
    risk=quantitative.report(engine,request.benchmark,request.sessions,request.window,as_of=closed.index[-1].date(),market_mode=request.market_mode,cutoff=boundary)
    rows=[]
    for ticker in request.companies:
        fundamental=fundamentals.report(engine,ticker,period=request.period,currency=request.currency,cutoff=request.cutoff,now=boundary)
        chart=technical.report(engine,ticker,cutoff=boundary,market_mode=request.market_mode)
        rows.append({'ticker':ticker,'fundamental':fundamental,
            'technical':{key:chart.get(key) for key in ('status','latest','freshness','methodology','coverage')},
            'quantitative':next((r for r in risk.get('stocks',[]) if r['ticker']==ticker),{'status':'unavailable'})})
    periods={(str(r['fundamental'].get('period_start')),str(r['fundamental'].get('period_end'))) for r in rows}
    missing=any(not r['fundamental'].get('period_end') for r in rows)
    return {'market_policy':policy(request.market_mode,boundary),'methodology_version':'comparison-v2','analysis_cutoff':boundary,'benchmark':request.benchmark,
        'sessions':request.sessions,'window':request.window,'currency':request.currency,'companies':rows,
        'periods_aligned':len(periods)==1 and not missing,
        'correlations':{k:{other:v for other,v in values.items() if other in request.companies}
            for k,values in risk.get('correlations',{}).items() if k in request.companies},
        'quantitative_methodology':risk.get('methodology'),
        'warnings':[policy(request.market_mode,boundary)['notice'],'Fiscal periods differ or are missing; compare each metric’s dates, currency and lineage.' if len(periods)!=1 or missing else 'Financial period dates align; accounting tags and business models can still differ.',
            'Selected companies are not automatically industry peers. No composite quality score or ranking is computed.',
            'No FX conversion is performed.']}
