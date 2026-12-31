"""Bounded reconstruction from the actual ledger; no hypothetical current-holdings backtest."""
from datetime import datetime,timedelta,timezone
from decimal import Decimal,localcontext
import math
import time
import numpy as np
import pandas as pd
from sqlalchemy import select
from backend import portfolio,quantitative
from backend.models import StockPrice
from backend.market_calendar import year_schedule
from backend.financial_data import utc
from backend.news_cache import digest
from backend import market_history

VERSION='portfolio-daily-performance-v1'


def finite(value):
    try:result=float(value)
    except (ValueError,TypeError,OverflowError):return None
    return result if math.isfinite(result) else None


def xirr(flows):
    """Only establish a root for conventional cash flows; reject ambiguous patterns."""
    if any(finite(value) is None for _,value in flows):return {'value_pct':None,'status':'unavailable','reason':'Cash-flow magnitude exceeds supported finite numeric solver range'}
    grouped={}
    for stamp,value in flows:grouped[stamp]=grouped.get(stamp,0.)+float(value)
    flows=sorted((stamp,value) for stamp,value in grouped.items() if value)
    unavailable=lambda reason:{'value_pct':None,'status':'unavailable','reason':reason}
    if any(not math.isfinite(value) for _,value in flows):return unavailable('Aggregated cash-flow magnitude exceeds numeric solver range')
    if len(flows)<2 or flows[0][0]>=flows[-1][0]:return unavailable('At least two distinct timestamps and opposite cash-flow signs required')
    signs=[1 if value>0 else -1 for _,value in flows]
    if signs[0]!=-1 or signs[-1]!=1 or sum(a!=b for a,b in zip(signs,signs[1:]))!=1:
        return unavailable('Nonconventional cash flows; a unique money-weighted solution is not established')
    scale=max(abs(value) for _,value in flows);origin=flows[0][0]
    years=[(stamp-origin).total_seconds()/(365*86400) for stamp,_ in flows]
    def npv(log_rate):return sum(value/scale*math.exp(-log_rate*year) for (_,value),year in zip(flows,years))
    lo,hi=math.log(1e-6),math.log1p(1e6);left,right=npv(lo),npv(hi)
    if left*right>0:return unavailable('No root bracketed in annual rate range (-99.9999%, 100000000%]')
    for iteration in range(100):
        mid=(lo+hi)/2;value=npv(mid)
        if abs(value)<1e-12 or hi-lo<1e-12:
            return {'value_pct':math.expm1(mid)*100,'status':'converged','iterations':iteration+1,'year_basis':365}
        if left*value<=0:hi=mid
        else:lo=mid;left=value
    return unavailable('Root solver iteration limit reached')


def report(engine,portfolio_id,*,cutoff=None,start=None,window=60,benchmark='SPY',owner=portfolio.OWNER,market_mode='retrospective'):
    with localcontext() as context:
        context.prec=60
        return _report(engine,portfolio_id,cutoff=cutoff,start=start,window=window,benchmark=benchmark,owner=owner,market_mode=market_mode)


def _report(engine,portfolio_id,*,cutoff,start,window,benchmark,owner,market_mode):
    engine=portfolio.reader(engine)
    now=datetime.now(timezone.utc);cutoff=cutoff or now
    if cutoff.tzinfo is None or cutoff>now or not 20<=window<=126:raise ValueError('Aware nonfuture cutoff and risk window 20..126 required')
    cutoff=cutoff.astimezone(timezone.utc)
    if start is not None:
        if start.tzinfo is None:raise ValueError('Aware start required')
        start=start.astimezone(timezone.utc)
    if benchmark not in ('SPY','QQQ') and not (benchmark=='DEMO_BENCH' and owner=='fictional-demo-owner'):raise ValueError('Unsupported benchmark')
    with engine.connect() as connection:
        account=portfolio.get(connection,portfolio_id,owner);entries=portfolio.transactions(connection,portfolio_id,cutoff)
    if not entries:return {'status':'unavailable','reason':'No transactions by cutoff','series':[],'risk':{},'methodology_version':VERSION}
    payloads=[e['payload'] for e in entries]
    first=utc(entries[0]['occurred_at']);start=start or max(first,cutoff-timedelta(days=365))
    if start.tzinfo is None or start>cutoff or cutoff-start>timedelta(days=366):raise ValueError('Performance range must be aware, ordered and at most 366 days')
    calendar=pd.concat([year_schedule(year) for year in range(start.year-1,cutoff.year+1)])
    calendar=calendar[calendar.market_close<=cutoff]
    dates=calendar.index[calendar.index.date>=start.date()]
    if not len(dates) or len(dates)>254:return {'status':'unavailable','reason':'Insufficient or excessive closed sessions','series':[],'risk':{}}
    before=calendar.index[calendar.index<dates[0]]
    prior=before[-1] if len(before) else dates[0]-pd.Timedelta(days=1)
    symbols=sorted({p['ticker'] for p in payloads if p.get('ticker')})
    if len(symbols)>50:raise ValueError('At most fifty historical symbols per performance query')
    with engine.connect() as connection:
        prices=connection.execute(market_history.closes().where(
            StockPrice.ticker.in_([*symbols,benchmark]),StockPrice.date>=prior.to_pydatetime(),
            StockPrice.date<=datetime.combine(dates[-1].date(),datetime.max.time())).limit(15001)).mappings().all()
    if len(prices)>15000:raise ValueError('Price query bound exceeded')
    prices=market_history.eligible(prices,market_mode,cutoff)
    quotes={(pd.Timestamp(r['date']).date(),r['ticker']):Decimal(str(r['close'])) for r in prices if math.isfinite(r['close']) and r['close']>0}
    if account['currency']!='USD' or not market_history.benchmark_allowed(benchmark):quotes={key:value for key,value in quotes.items() if key[1]!=benchmark}
    def ledger_at(stamp):return portfolio.book([e['payload'] for e in entries if utc(e['occurred_at'])<=stamp])
    def value_at(ledger,day):
        if account['currency']!='USD' and ledger['positions']:return None
        if any((day,p['ticker']) not in quotes for p in ledger['positions']):return None
        return ledger['cash']+sum((p['quantity']*quotes[(day,p['ticker'])] for p in ledger['positions']),Decimal(0))
    previous_close=calendar.loc[prior,'market_close'].to_pydatetime() if prior in calendar.index else datetime.combine(prior.date(),datetime.min.time(),timezone.utc)
    initial_ledger=ledger_at(previous_close);initial=value_at(initial_ledger,prior.date())
    valid_flows=True
    for entry in entries:
        if time.monotonic()>engine.deadline:raise TimeoutError('Portfolio flow analysis deadline reached')
        if entry['payload']['kind'] not in ('deposit','withdrawal') or utc(entry['occurred_at'])<=previous_close:continue
        stamp=utc(entry['occurred_at'])
        preceding=portfolio.book([e['payload'] for e in entries if (utc(e['occurred_at']),utc(e['created_at']),e['id'])<
            (stamp,utc(entry['created_at']),entry['id'])])
        closed_before=calendar[calendar.market_close<stamp]
        boundary=closed_before.iloc[-1].market_close.to_pydatetime() if len(closed_before) else previous_close
        day_open_book=ledger_at(boundary)
        internal_before_flow=any(boundary<utc(e['occurred_at'])<stamp and e['payload']['kind'] not in ('deposit','withdrawal') for e in entries)
        cash_only_unchanged=not preceding['positions'] and not day_open_book['positions'] and not internal_before_flow
        declared_start=account['settings']['flow_convention']=='start_of_day' and stamp.time()==datetime.min.time()
        if not cash_only_unchanged and not declared_start:valid_flows=False
    splits=any(p['kind']=='split' for p in payloads)
    supported=valid_flows and not splits
    wealth=1.;high=1.;underwater=0;max_duration=0;max_drawdown=0.;series=[];risk_records=[]
    if initial is not None and supported:risk_records.append({'date':prior,'ticker':'PORT','close':100.,'volume':0.})
    bench=quotes.get((prior.date(),benchmark))
    if bench is not None:risk_records.append({'date':prior,'ticker':benchmark,'close':float(bench),'volume':0.})
    flows=[];net_flows=Decimal(0);dividends=Decimal(0);previous=initial
    if initial and initial>0:flows.append((previous_close,-initial))
    for day in dates:
        if time.monotonic()>engine.deadline:raise TimeoutError('Portfolio analysis deadline reached; narrow the history')
        close=calendar.loc[day,'market_close'].to_pydatetime();ledger=ledger_at(close);value=value_at(ledger,day.date())
        todays=[e for e in entries if previous_close<utc(e['occurred_at'])<=close]
        external=Decimal(0)
        for entry in todays:
            tx=entry['payload'];amount=Decimal(tx['cash_amount'])
            if tx['kind'] in ('deposit','withdrawal'):
                change=amount if tx['kind']=='deposit' else -amount;external+=change;flows.append((utc(entry['occurred_at']),-change))
            if tx['kind']=='dividend':dividends+=amount
        net_flows+=external
        denominator=previous+external if previous is not None else None
        daily=finite(value/denominator-1) if supported and value is not None and denominator is not None and denominator>0 else None
        if daily is None:wealth=None
        elif wealth is not None:
            wealth=finite(wealth*(1+daily))
            if wealth is not None:
                high=max(high,wealth);drawdown=(wealth/high-1)*100;max_drawdown=min(max_drawdown,drawdown)
                underwater=underwater+1 if drawdown<-1e-10 else 0;max_duration=max(max_duration,underwater)
        series.append({'date':day.date().isoformat(),'value':value,'external_flow':external,'daily_return_pct':daily*100 if daily is not None else None,
            'benchmark_return_pct':finite((quotes[(day.date(),benchmark)]/bench-1)*100) if bench and (day.date(),benchmark) in quotes else None,
            'cumulative_return_pct':(wealth-1)*100 if wealth is not None else None,'drawdown_pct':(wealth/high-1)*100 if wealth is not None else None})
        risk_records.append({'date':day,'ticker':'PORT','close':wealth*100 if wealth is not None and wealth>0 else np.nan,'volume':0.})
        price=quotes.get((day.date(),benchmark))
        if price is not None:risk_records.append({'date':day,'ticker':benchmark,'close':float(price),'volume':0.})
        previous=value;previous_close=close
    final=series[-1]['value']
    if final is not None:flows.append((previous_close,final))
    money=xirr(flows) if final is not None and initial is not None else {'value_pct':None,'status':'unavailable','reason':'Missing endpoint valuation'}
    if splits:money={'value_pct':None,'status':'unavailable','reason':'Historical split/price basis is not independently established'}
    risk={};risk_data={}
    if wealth is not None:
        risk_data=quantitative.metrics(pd.DataFrame(risk_records),['PORT'],benchmark,sessions=min(126,len(dates)),window=window,as_of=dates[-1])
        risk={k:v for k,v in (risk_data.get('stocks') or [{}])[0].items() if k in ('beta','annualized_volatility_pct','sharpe_zero_rf','relative_return_pp')}
        returns=np.asarray([r['daily_return_pct']/100 for r in series[-window:] if r['daily_return_pct'] is not None])
        downside=np.sqrt(np.mean(np.minimum(returns,0)**2)) if len(returns)==window else None
        risk['sortino_zero_rf']=finite(returns.mean()/downside*np.sqrt(252)) if downside is not None and math.isfinite(downside) and downside>1e-12 else None
        aligned=[]
        for index,day in enumerate(dates):
            previous_day=prior if index==0 else dates[index-1]
            a,b=quotes.get((previous_day.date(),benchmark)),quotes.get((day.date(),benchmark))
            movement=finite(b/a-1) if a and b else None
            if movement is not None and series[index]['daily_return_pct'] is not None:aligned.append((day.date(),series[index]['daily_return_pct']/100-movement))
        last_dates={d.date() for d in dates[-window:]};excess=[v for d,v in aligned if d in last_dates]
        risk['tracking_error_pct']=finite(np.std(excess,ddof=1)*np.sqrt(252)*100) if len(excess)==window else None
        risk.update(max_drawdown_pct=max_drawdown,max_drawdown_duration_sessions=max_duration)
    reason=None if wealth is not None else 'Exact/declared flow valuations or complete closed-session prices are unavailable; no deposit jump treated as return.'
    if splits:reason='Manual split events cannot establish the historical provider price adjustment basis; returns withheld.'
    return {'status':'indicative' if wealth is not None else 'incomplete','reason':reason,'methodology_version':VERSION,
        'market_policy':market_history.policy(market_mode,cutoff),
        'snapshot_id':digest([VERSION,market_history.policy(market_mode,cutoff),portfolio_id,owner,[(e['id'],e['fingerprint']) for e in entries],series,benchmark,window]),
        'start':dates[0].date().isoformat(),'end':dates[-1].date().isoformat(),'series':series,
        'initial_value':initial,'final_value':final,'net_external_flows':net_flows,
        'investment_gain':final-initial-net_flows if final is not None and initial is not None else None,
        'dividend_income':dividends,'time_weighted_return_pct':(wealth-1)*100 if wealth is not None else None,
        'money_weighted_return':money,'risk':risk,'risk_window':window,'annualization_sessions':252,'risk_free_rate':0,
        'benchmark':benchmark,'benchmark_status':risk_data.get('benchmark_status','unavailable'),
        'valuation_baseline_date':prior.date().isoformat(),
        'benchmark_basis':'Daily-close price return excluding distributions; portfolio includes user-recorded dividends/fees. Descriptive comparison, not like-for-like total-return alpha.',
        'benchmark_return_pct':finite((quotes[(dates[-1].date(),benchmark)]/bench-1)*100) if bench and (dates[-1].date(),benchmark) in quotes else None,
        'limitations':['Reconstruction of the actual immutable user ledger, not a current-holdings hypothetical backtest.',
            'Daily TWR requires exact cash-only flow valuations or an explicitly selected start-of-day convention with midnight UTC flows. It is not exact intraday TWR.',
            'Missing daily prices are never forward-filled. Revised Yahoo split-adjusted history and incomplete corporate actions limit historical accuracy.',
            'Sharpe/Sortino assume zero risk-free rate, sample volatility and 252 sessions/year. Beta requires a full common benchmark window.',
            'XIRR uses actual timestamps/365-day years, bounded bisection, and rejects nonconventional sign patterns; no unique solution is presumed.']}
