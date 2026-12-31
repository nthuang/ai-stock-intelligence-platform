"""Bounded, read-only cross-domain screening. No provider calls or scoring model."""
from datetime import datetime, timezone
from contextlib import contextmanager
from hashlib import sha256
import json
import math
import os
import time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictInt, field_validator, model_validator
from sqlalchemy import text,select,func
from backend import fundamentals, technical, quantitative, universe
from backend.market_calendar import year_schedule
from backend.models import StockPrice

VERSION = 'deterministic-screen-v1'
PATTERNS = ('double_top','double_bottom','head_shoulders','inverse_head_shoulders',
            'ascending_triangle','descending_triangle','symmetrical_triangle','rectangle')
METRICS = {}


def finite_number(value):
    try:return math.isfinite(value)
    except (OverflowError,TypeError,ValueError):return False


def register(domain, key, unit, definition, boolean=False):
    METRICS[f'{domain}.{key}'] = dict(domain=domain, key=key, unit=unit,
        definition=definition, type='boolean' if boolean else 'number')


for key in ('market_cap','trailing_pe','price_to_sales','price_to_book','ev_ebitda',
            'price_to_free_cash_flow','free_cash_flow_yield','revenue','revenue_growth_yoy',
            'net_income_growth_yoy','eps_growth_yoy','free_cash_flow_growth_yoy','gross_margin',
            'operating_margin','net_margin','roe','roa','current_ratio','debt_to_equity',
            'net_debt','interest_coverage','free_cash_flow'):
    unit = 'currency' if key in ('market_cap','revenue','net_debt','free_cash_flow') else 'percent' if (
        key.endswith('_yoy') or key.endswith('_margin') or key in ('roe','roa','free_cash_flow_yield')) else 'ratio'
    register('fundamental', key, unit, fundamentals.DEFINITIONS[key])
for key in ('rsi_14','adx_14','plus_di_14','minus_di_14','stochastic_k','stochastic_d',
            'cci','williams_r','roc_pct','cmf','relative_volume','sma_20_slope_pct','ma_alignment',
            'trend_consistency','normalized_atr_pct','bb_width_pct','historical_volatility_pct',
            'distance_high_52w_pct','distance_low_52w_pct','distance_sma_20_pct',
            'distance_sma_50_pct','distance_sma_200_pct','macd_histogram'):
    unit = 'percent' if key.endswith('_pct') or key in ('rsi_14','stochastic_k','stochastic_d','williams_r','plus_di_14','minus_di_14','adx_14') else 'ratio'
    register('technical',key,unit,technical.METHOD['formulas'].get(key, 'Daily-bar '+key+'; see technical methodology.'))
for key,definition in {
    'above_sma_20':'Closed price > SMA20; unavailable until 20 valid sessions.',
    'above_sma_50':'Closed price > SMA50; unavailable until 50 valid sessions.',
    'above_sma_200':'Closed price > SMA200; unavailable until 200 valid sessions.',
    'aligned_uptrend':'SMA20 > SMA50 > SMA200; direction, not strength or forecast.',
    'macd_positive':'MACD histogram > 0; not a forecast.',
    'volatility_contraction':'Bollinger width < .75 × prior 20 widths median.',
    'breakout':'Confirmed close > prior 20 highs × 1.01 in last five sessions.',
    'breakdown':'Confirmed close < prior 20 lows × .99 in last five sessions.',
}.items(): register('technical',key,'boolean',definition,True)
for key in PATTERNS:
    register('technical','pattern_'+key,'boolean','Currently confirmed '+key+' with confirmation in last five closed sessions. Geometric rule, not predictive validity.',True)
for key in ('cumulative_return_pct','relative_return_pp','annualized_volatility_pct','beta',
            'sharpe_zero_rf','max_drawdown_pct','relative_volume','return_zscore'):
    register('risk',key,'percent' if key.endswith('_pct') else 'percentage_points' if key.endswith('_pp') else 'ratio',
        'Existing aligned risk calculation: '+key+'. Full common windows required; price returns exclude dividends; Sharpe uses zero risk-free rate.')


class Contract(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Condition(Contract):
    metric: str=Field(max_length=80)
    op: Literal['gt','gte','lt','lte','eq','between']
    value: StrictBool | StrictFloat | StrictInt
    upper: StrictFloat | StrictInt | None = None

    @model_validator(mode='after')
    def valid(self):
        definition = METRICS.get(self.metric)
        if not definition: raise ValueError('Unknown screening metric')
        if definition['type']=='boolean':
            if self.op!='eq' or type(self.value) is not bool or self.upper is not None:
                raise ValueError('Boolean metrics require eq and a boolean value')
        else:
            if type(self.value) is bool or not finite_number(self.value): raise ValueError('Finite numeric value required')
            if self.op=='between':
                if self.upper is None or not finite_number(self.upper) or self.upper<self.value:
                    raise ValueError('between requires ordered finite bounds')
            elif self.upper is not None: raise ValueError('upper is only valid for between')
        return self


class Group(Contract):
    combine: Literal['and','or']='and'
    conditions: list[Condition]=Field(min_length=1,max_length=10)


from backend.market_history import MarketMode, policy


class ScreenRequest(Contract):
    market_mode: MarketMode = 'retrospective'
    universe: Literal['watchlist','custom','demo']='watchlist'
    tickers: list[str]=Field(default_factory=list,max_length=20)
    cutoff: datetime | None=None
    period: Literal['annual','quarterly','ttm']='ttm'
    currency: str=Field(default='USD',pattern='^[A-Z]{3}$')
    benchmark: Literal['SPY','QQQ']='SPY'
    sessions: int=Field(default=21,ge=1,le=126)
    window: int=Field(default=60,ge=20,le=126)
    combine: Literal['and','or']='and'
    groups: list[Group]=Field(default_factory=list,max_length=4)
    columns: list[str]=Field(default_factory=lambda:['technical.rsi_14','fundamental.revenue_growth_yoy','risk.beta'],max_length=20)
    sort: str=Field(default='ticker',max_length=80)
    descending: bool=False
    offset: int=Field(default=0,ge=0,le=20)
    limit: int=Field(default=20,ge=1,le=20)
    include_excluded: bool=True

    @field_validator('cutoff')
    @classmethod
    def aware(cls,value):
        if value and (value.tzinfo is None or value>datetime.now(timezone.utc)):
            raise ValueError('cutoff must be timezone-aware and not in the future')
        return value

    @model_validator(mode='after')
    def bounded(self):
        if len({*self.columns})!=len(self.columns): raise ValueError('Duplicate columns')
        if any(key not in METRICS for key in self.columns) or self.sort not in ('ticker',*METRICS):
            raise ValueError('Unknown column or sort metric')
        if sum(len(g.conditions) for g in self.groups)>20: raise ValueError('At most 20 conditions')
        if self.universe=='custom' and not self.tickers: raise ValueError('Custom universe needs explicit tickers')
        if self.universe!='custom' and self.tickers: raise ValueError('Tickers only apply to custom universe')
        normalized=[v.strip().upper() for v in self.tickers]
        if len(set(normalized))!=len(normalized): raise ValueError('Duplicate tickers')
        self.tickers=normalized
        return self


class HistoryRequest(Contract):
    screen: ScreenRequest
    cutoffs: list[datetime]=Field(min_length=1,max_length=8)

    @field_validator('cutoffs')
    @classmethod
    def dates(cls,values):
        for value in values: ScreenRequest.aware(value)
        if len(set(values))!=len(values): raise ValueError('Duplicate cutoffs')
        return sorted(values)


def universes(engine):
    symbols=sorted(universe.names(engine))
    return {'max_companies':20,'universes':[
        {'id':'watchlist','tickers':symbols,'source':'Current monitored-equity membership; not historical index constituents.'},
        {'id':'custom','tickers':symbols,'source':'Explicit subset of current monitored equities.'},
        *([{'id':'demo','tickers':['DEMO'],'source':'Explicit fictional educational company and fictional benchmark.'}]
          if os.getenv('DATA_MODE')=='demo' else [])],
        'limitations':['No complete exchange or sector universe is stored. No historical membership snapshots. Sector filtering is unavailable without reliable metadata.']}


def compare(value, condition):
    # Missing is never equal to false/zero and never included by either AND or OR.
    if value is None:return False
    target=condition.value
    return {'gt':lambda:value>target,'gte':lambda:value>=target,'lt':lambda:value<target,
        'lte':lambda:value<=target,'eq':lambda:value==target,
        'between':lambda:target<=value<=condition.upper}[condition.op]()


def evaluate(values, request):
    explanations=[]; groups=[]
    for group in request.groups:
        outcomes=[]
        for condition in group.conditions:
            observation=values[condition.metric];value=observation['value'];passed=compare(value,condition)
            outcomes.append(passed)
            explanations.append({**condition.model_dump(),'actual':value,'passed':passed,
                                 'reason':observation.get('reason') if value is None else 'Compared stored deterministic value.'})
        groups.append(all(outcomes) if group.combine=='and' else any(outcomes))
    return (all(groups) if request.combine=='and' else any(groups)) if groups else True, explanations


def closed_session(cutoff):
    cutoff=cutoff.astimezone(timezone.utc)
    schedule=year_schedule(cutoff.year)
    closed=schedule[schedule.market_close<=cutoff]
    if closed.empty:
        previous=year_schedule(cutoff.year-1)
        closed=previous[previous.market_close<=cutoff]
    return closed.index[-1].date()


def observation(value,unit,**provenance):
    if value is not None and type(value) is not bool:
        value=float(value)
        if not math.isfinite(value):value=None
    return {'value':value,'unit':unit,'status':'available' if value is not None else 'unavailable',**provenance}


def technical_values(report, keys):
    latest=report.get('latest') or {}; analysis=report.get('analysis') or {}
    recent={row['date'] for row in report.get('series',[])[-5:]}
    result={}
    for key in keys:
        name=key.split('.',1)[1];value=latest.get(name)
        if name.startswith('above_sma_'):
            average=latest.get(name.removeprefix('above_'));close=latest.get('close')
            value=close>average if close is not None and average is not None else None
        elif name=='aligned_uptrend': value=latest.get('ma_alignment')==1 if latest.get('ma_alignment') is not None else None
        elif name=='macd_positive': value=latest.get('macd_histogram')>0 if latest.get('macd_histogram') is not None else None
        elif name=='volatility_contraction':value=bool(value) if value is not None else None
        elif name in ('breakout','breakdown') or name.startswith('pattern_'):
            minimum=30 if name.startswith('pattern_') else 25
            enough=len(report.get('series',[]))>=minimum and all(r.get('valid') for r in report['series'][-minimum:])
            entries=analysis.get('patterns',[]) if name.startswith('pattern_') else analysis.get('events',[])
            value=any(e['kind']==name.removeprefix('pattern_') and e.get('status','confirmed')=='confirmed' and
                e.get('confirmation_date',e.get('date')) in recent for e in entries) if enough else None
        result[key]=observation(value,METRICS[key]['unit'],date=latest.get('date'),
            observed_at=latest.get('observed_at'),session_status=latest.get('session_status'),
            synthetic=report.get('synthetic',False),methodology_version=technical.METHOD.get('version'),
            structure_version=analysis.get('methodology_version'),parameters=report.get('parameters'),
            reason=None if value is not None else 'Insufficient contiguous valid closed-bar history or undefined calculation.',
            stale=report.get('availability',{}).get('stale',True))
    return result


class ReadEngine:
    """Request-local connection policy; never changes a pool's/session's settings."""
    def __init__(self,engine,deadline):self.engine,self.deadline=engine,deadline

    @contextmanager
    def connect(self):
        remaining=self.deadline-time.monotonic()
        if remaining<=0:raise TimeoutError('Screening computation deadline reached')
        with self.engine.connect() as connection:
            if self.engine.dialect.name=='postgresql':
                connection.execute(text('SET TRANSACTION READ ONLY'))
                connection.execute(text("SELECT set_config('statement_timeout', :timeout, true)"),
                    {'timeout':str(max(1,min(2000,int(remaining*1000))))})
            yield connection


def search(engine,request,*,now=None,deadline=None):
    request=ScreenRequest.model_validate(request)
    now=now or datetime.now(timezone.utc);cutoff=request.cutoff or now
    deadline=deadline or time.monotonic()+20
    engine=ReadEngine(engine,deadline)
    identities=universe.names(engine);monitored=sorted(identities)
    if request.universe=='demo':
        if os.getenv('DATA_MODE')!='demo': raise ValueError('Synthetic universe requires offline demo mode')
        if request.market_mode=='strict':raise ValueError('Synthetic prices have no recorded observation times')
        symbols=['DEMO']
    elif request.universe=='custom':
        if not set(request.tickers)<=set(monitored): raise ValueError('Custom universe must be a subset of monitored equities')
        symbols=sorted(request.tickers)
    else:symbols=monitored
    if len(symbols)>20:raise ValueError('Screening supports at most 20 companies; select a custom subset')
    needed=set(request.columns)|{c.metric for g in request.groups for c in g.conditions}
    if request.sort!='ticker':needed.add(request.sort)
    domains={key.split('.')[0] for key in needed};as_of=closed_session(cutoff)
    risk={};risk_report={}
    if 'risk' in domains:
        if request.universe=='demo':
            from backend.technical_demo import risk as demo_risk
            risk_report=demo_risk(cutoff,request.sessions,request.window)
        else:
            risk_date=as_of
            if request.cutoff is None and request.market_mode!='strict':
                # Current screens reuse the latest stored CLOSED endpoint and label staleness.
                with engine.connect() as connection:
                    latest=connection.scalar(select(func.max(StockPrice.date)).where(StockPrice.ticker.in_(symbols),
                        StockPrice.date<=datetime.combine(as_of,datetime.max.time())))
                if latest:risk_date=latest.date()
            risk_report=quantitative.report(engine,request.benchmark,request.sessions,request.window,as_of=risk_date,market_mode=request.market_mode,cutoff=cutoff)
        risk={r['ticker']:r for r in risk_report.get('stocks',[])}
    rows=[]
    for ticker in symbols:
        if time.monotonic()>deadline: raise TimeoutError('Screening computation deadline reached; narrow the universe or metrics')
        values={};warnings=[]
        if 'technical' in domains:
            data=technical.report(engine,ticker,market_mode=request.market_mode,cutoff=request.cutoff,end=as_of,now=now,synthetic=request.universe=='demo')
            values.update(technical_values(data,[k for k in needed if k.startswith('technical.')]))
        if 'fundamental' in domains:
            data=fundamentals.report(engine,ticker,cutoff=request.cutoff,now=cutoff,period=request.period,currency=request.currency,limit=4)
            for key in needed:
                if not key.startswith('fundamental.'):continue
                name=key.split('.')[1];metric=data.get('metrics',{}).get(name) or {};value=metric.get('value')
                reason=metric.get('reason') or data.get('reason')
                if name in ('trailing_pe','price_to_sales','price_to_book','ev_ebitda','price_to_free_cash_flow') and value is not None and value<=0:
                    value=None;reason='Nonpositive valuation multiple is not an eligible cheap positive ratio.'
                values[key]=observation(value,metric.get('unit',METRICS[key]['unit']),
                    reason=(reason or 'Compatible financial observation unavailable by cutoff.') if value is None else None,period=data.get('period'),
                    period_start=data.get('period_start'),period_end=data.get('period_end'),currency=data.get('currency'),
                    observation_ids=metric.get('observation_ids',[]),sources=[{k:v for k,v in source.items() if k in
                        ('id','provider','tag','value','unit','start','end','filed','available_at','source_url','accession')}
                        for source in data.get('sources',[]) if source.get('id') in metric.get('observation_ids',[])],
                    retrieved_at=data.get('retrieved_at'),market_snapshot_id=data.get('market_snapshot_id'),
                    quote_utc=(data.get('market_snapshot') or {}).get('quote_utc'),earnings_basis=data.get('earnings_basis'),
                    synthetic=data.get('synthetic',False),refresh=data.get('refresh'),
                    data_status=data.get('status'),stale=data.get('status')=='stale')
            warnings.extend(data.get('limitations',[]))
            if data.get('period_end'):warnings.append('Financial period '+str(data.get('period_start'))+' to '+str(data['period_end'])+'; compare periods before ranking.')
        if 'risk' in domains:
            for key in needed:
                if key.startswith('risk.'):
                    value=risk.get(ticker,{}).get(key.split('.')[1])
                    values[key]=observation(value,METRICS[key]['unit'],date=risk_report.get('as_of'),
                        benchmark=risk_report.get('benchmark'),sessions=request.sessions,window=request.window,
                        stale=bool(risk_report.get('as_of') and risk_report['as_of']<closed_session(now).isoformat()),
                        synthetic=request.universe=='demo',methodology=risk_report.get('methodology'),
                        reason=None if value is not None else 'Insufficient aligned window, unavailable benchmark or undefined variance.')
        matched,reasons=evaluate(values,request)
        if any(v['value'] is None for v in values.values()):warnings.append('Some requested metrics are unavailable; missing filter values cannot pass.')
        if any(v.get('stale') for v in values.values()):warnings.append('Stored observations include stale data.')
        if time.monotonic()>deadline:raise TimeoutError('Screening computation deadline reached; narrow the universe or metrics')
        rows.append({'ticker':ticker,'company_name':'Fictional DEMO Learning Company' if ticker=='DEMO' else identities[ticker],
                     'matched':matched,'values':values,'conditions':reasons,'warnings':list(dict.fromkeys(warnings))})
    # Stable ticker order for ties; unavailable values ALWAYS last, even descending.
    matches=[r for r in rows if r['matched']]
    if request.sort!='ticker':
        available=[r for r in matches if r['values'][request.sort]['value'] is not None]
        available.sort(key=lambda r:r['values'][request.sort]['value'],reverse=request.descending)
        matches=available+[r for r in matches if r['values'][request.sort]['value'] is None]
    else:matches.sort(key=lambda r:r['ticker'],reverse=request.descending)
    identity={'version':VERSION,'request':request.model_dump(mode='json',exclude={'offset','limit','include_excluded'}),
        'cutoff':cutoff.isoformat(),'membership':symbols,'rows':rows}
    digest=sha256(json.dumps(identity,sort_keys=True,default=str,allow_nan=False).encode()).hexdigest()
    return {'market_policy':policy(request.market_mode,cutoff),'methodology_version':VERSION,'snapshot_id':digest,'analysis_cutoff':cutoff.isoformat(),
        'universe':{'id':request.universe,'tickers':symbols,'membership_basis':'Current membership, not a historical constituent snapshot.',
            'membership_observed_at':now.isoformat(),'historical_effective_date':None,
            'source':'Fictional offline fixture' if request.universe=='demo' else 'Stored monitored-equity watchlist',
            'synthetic':request.universe=='demo'},'request':request.model_dump(mode='json'),
        'total_candidates':len(rows),'total_matches':len(matches),'rows':matches[request.offset:request.offset+request.limit],
        'excluded':[r for r in rows if not r['matched']] if request.include_excluded else [],
        'limitations':['Research filter matches, not investment recommendations or a quality score.',
            policy(request.market_mode,cutoff)['notice']+' Current universe membership can introduce survivorship bias.',
            'Current-only valuation quotes are unavailable at explicit historical cutoffs; financial observations require availability by cutoff.',
            'Periods, currencies, stale history and missing coverage must be checked before comparison. No currency conversion.',
            *(['All DEMO prices, statements and benchmark values are fictional.'] if request.universe=='demo' else [])]}


def history(engine,request):
    request=HistoryRequest.model_validate(request);deadline=time.monotonic()+30
    results=[search(engine,request.screen.model_copy(update={'cutoff':cutoff}),deadline=deadline) for cutoff in request.cutoffs]
    return {'snapshots':results,'limitation':'Descriptive historical screen membership only. No strategy returns, optimization, index constituent reconstruction or predictive validation.'}


def presets():
    # Visible, editable example thresholds; never hidden scoring weights.
    examples=[
        ('growth_quality','Growth and profitability',[('fundamental.revenue_growth_yoy','gte',10),('fundamental.operating_margin','gt',0)]),
        ('value','Positive earnings valuation',[('fundamental.trailing_pe','between',5,25),('fundamental.free_cash_flow','gt',0)]),
        ('momentum','Trend and momentum',[('technical.above_sma_200','eq',True),('technical.rsi_14','between',50,70)]),
        ('oversold','Low RSI observation',[('technical.rsi_14','lt',30)]),
        ('breakout','Recent closed-bar breakout',[('technical.breakout','eq',True),('technical.relative_volume','gte',1.5)]),
        ('low_volatility','Lower observed volatility',[('risk.annualized_volatility_pct','lt',20)]),
        ('financial_health','Liquidity and debt',[('fundamental.current_ratio','gte',1.5),('fundamental.debt_to_equity','lte',1)]),
        ('profitability','Profitability research',[('fundamental.operating_margin','gte',15),('fundamental.roe','gt',10)]),
        ('combined','Growth and technical position',[('fundamental.revenue_growth_yoy','gt',0),('technical.above_sma_200','eq',True)]),
        ('cash_flow','Positive cash flow',[('fundamental.free_cash_flow','gt',0),('fundamental.free_cash_flow_growth_yoy','gt',0)]),
        ('contraction','Observed volatility contraction',[('technical.volatility_contraction','eq',True)])]
    result=[]
    for id,label,conditions in examples:
        parsed=[Condition(metric=v[0],op=v[1],value=v[2],upper=v[3] if len(v)>3 else None) for v in conditions]
        screen=ScreenRequest(groups=[Group(conditions=parsed)],columns=[c.metric for c in parsed])
        result.append({'id':id,'name':label,'description':'Editable educational example. Thresholds are conventions for exploration, not a validated strategy.',
                       'screen':screen.model_dump(mode='json')})
    return result
