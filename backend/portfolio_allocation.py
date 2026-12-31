"""Descriptive allocation; optional targets are supplied explicitly, never optimized."""
from datetime import datetime,timedelta,timezone
from decimal import Decimal,localcontext
import math,re
import numpy as np
import pandas as pd
from pydantic import BaseModel,ConfigDict,field_validator
from sqlalchemy import select
from backend import portfolio
from backend.models import StockPrice
from backend.market_calendar import year_schedule


class Targets(BaseModel):
    model_config=ConfigDict(extra='forbid')
    weights:dict[str,Decimal]
    @field_validator('weights',mode='before')
    @classmethod
    def decimals(cls,values):
        if not isinstance(values,dict) or not 1<=len(values)<=21:raise ValueError('One to twenty-one explicit target weights required')
        if any(isinstance(v,(float,bool)) for v in values.values()):raise ValueError('Use decimal strings for target weights')
        return values
    @field_validator('weights')
    @classmethod
    def sum_to_one(cls,values):
        if any(not re.fullmatch(r'CASH|[A-Z]{1,5}(?:-[A-Z])?',k) or not v.is_finite() or v<0 or v>1 for k,v in values.items()) or sum(values.values())!=1:
            raise ValueError('Explicit nonnegative weights must sum exactly to one; include CASH when desired')
        return values


def _report(engine,portfolio_id,*,cutoff=None,window=60,owner=portfolio.OWNER,targets=None,market_mode='retrospective'):
    engine=portfolio.reader(engine)
    if not 20<=window<=126:raise ValueError('Risk window must be 20..126')
    from backend import market_history
    state=portfolio.snapshot(engine,portfolio_id,cutoff=cutoff,owner=owner,market_mode=market_mode);positions=state['positions'];total=state['total_value']
    weights={p['ticker']:p['weight'] for p in positions}
    weights['CASH']=state['cash']/total if total else None
    ordered=sorted((v for k,v in weights.items() if k!='CASH' and v is not None),reverse=True)
    equity=sum((p['market_value'] for p in positions if p['market_value'] is not None),Decimal(0))
    complete=all(p['market_value'] is not None for p in positions)
    hhi=sum((p['market_value']/equity)**2 for p in positions) if complete and equity else None
    symbols=[p['ticker'] for p in positions];correlations={};contributions=None
    cutoff=cutoff or datetime.now(timezone.utc);last=portfolio.closed_session(cutoff)
    calendar=pd.concat([year_schedule(y) for y in range(last.year-1,last.year+1)])
    days=calendar.index[calendar.index.date<=last][-window-1:]
    if symbols:
        with engine.connect() as connection:
            rows=connection.execute(market_history.closes().where(StockPrice.ticker.in_(symbols),
                StockPrice.date>=days[0].to_pydatetime(),StockPrice.date<=datetime.combine(last,datetime.max.time())).limit(2600)).mappings().all()
        frame=pd.DataFrame(market_history.eligible(rows,market_mode,cutoff))
        if not frame.empty:
            closes=frame.pivot(index='date',columns='ticker',values='close').reindex(index=days,columns=symbols)
            closes=closes.where(np.isfinite(closes)&(closes>0));returns=closes.pct_change(fill_method=None).tail(window)
            for a in symbols:
                correlations[a]={}
                for b in symbols:
                    pair=returns[[a]] if a==b else returns[[a,b]]
                    valid=len(pair.dropna())==window and all(pair.std(ddof=1)>1e-12)
                    value=returns[a].corr(returns[b]) if valid else np.nan
                    correlations[a][b]=float(value) if np.isfinite(value) else None
            if complete and total and len(returns.dropna())==window:
                covariance=returns.cov().to_numpy();w=np.asarray([float(weights[s]) for s in symbols]);variance=float(w@covariance@w)
                if variance>1e-16:contributions={s:float(v) for s,v in zip(symbols,w*(covariance@w)/variance)}
    differences={}
    if targets:
        target=Targets.model_validate(targets).weights
        for symbol in sorted(set(weights)|set(target)):
            current=weights.get(symbol,Decimal(0));desired=target.get(symbol,Decimal(0))
            difference=desired-current if current is not None else None
            differences[symbol]={'current_weight':current,'user_target':desired,'difference':difference,
                'hypothetical_amount':difference*total if difference is not None and total is not None else None}
    return {'market_policy':state['market_policy'],'snapshot_id':state['snapshot_id'],'analysis_cutoff':state['analysis_cutoff'],'weights':weights,
        'sector_allocation':{'unknown_equities':sum(ordered,Decimal(0)) if complete else None,'cash':weights['CASH']},
        'top_three_weight':sum(ordered[:3],Decimal(0)) if complete else None,'top_five_weight':sum(ordered[:5],Decimal(0)) if complete else None,
        'equity_hhi':hhi,'effective_equity_positions':1/hhi if hhi else None,
        'holding_return_correlations':correlations,'correlation_window':window,
        'current_weight_variance_contributions':contributions,'user_target_differences':differences,
        'limitations':['Sector data is unavailable; no sector classification was invented.',
            'HHI uses equity weights normalized to total equity value; cash is shown separately.',
            'Covariance contributions use current weights and complete common price returns. They are hypothetical current-weight risk estimates, not realized historical attribution.',
            'Target differences are arithmetic under explicit user targets, not recommended allocations or executable trades.']}


def report(engine,portfolio_id,*,cutoff=None,window=60,owner=portfolio.OWNER,targets=None,market_mode='retrospective'):
    with localcontext() as context:
        context.prec=60
        return _report(engine,portfolio_id,cutoff=cutoff,window=window,owner=owner,targets=targets,market_mode=market_mode)
