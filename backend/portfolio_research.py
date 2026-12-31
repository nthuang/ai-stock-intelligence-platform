"""Server-only runtime capability for one authorized portfolio snapshot.

Never accepted from JSON; never persisted as a durable checkpoint capability.
"""
from datetime import datetime,timezone
from decimal import Decimal
import os
from fastapi.encoders import jsonable_encoder
from backend import portfolio,portfolio_performance,portfolio_allocation
from backend.news_cache import digest


def run(engine,portfolio_id,question,*,cutoff=None,owner=portfolio.OWNER,synthetic=False,market_mode='retrospective',**kwargs):
    read_engine=portfolio.reader(engine)
    cutoff=cutoff or datetime.now(timezone.utc)
    holdings=portfolio.snapshot(read_engine,portfolio_id,cutoff=cutoff,market_mode=market_mode,owner=owner)
    performance=portfolio_performance.report(read_engine,portfolio_id,cutoff=cutoff,market_mode=market_mode,owner=owner,benchmark='DEMO_BENCH' if synthetic else 'SPY')
    allocation=portfolio_allocation.report(read_engine,portfolio_id,cutoff=cutoff,market_mode=market_mode,owner=owner)
    identity=digest([owner,portfolio_id,holdings['snapshot_id'],performance.get('snapshot_id'),allocation['snapshot_id']])
    base={'market_policy':holdings['market_policy'],'status':'ok','snapshot_id':identity,'portfolio_id':str(portfolio_id),'owner_scope':owner,
        'analysis_cutoff':cutoff.isoformat(),'synthetic':synthetic,
        'limitations':[*holdings['limitations'],*performance.get('limitations',[])],
        'reason':performance.get('reason'),
        'methodology_versions':[portfolio.VERSION,portfolio_performance.VERSION,'portfolio-allocation-v1']}
    currency=holdings['portfolio']['currency']
    def metric(value,unit):return {'value':value,'unit':unit}
    account={k:metric(holdings.get(k),currency) for k in ('total_value','cash','net_contributions','realized_pnl','dividends','fees')}
    for row in holdings['positions']:account[row['ticker']+'_shares']=metric(row['quantity'],'shares')
    historical={'time_weighted_return_pct':metric(performance.get('time_weighted_return_pct'),'%'),
        'investment_gain':metric(performance.get('investment_gain'),currency),
        'money_weighted_return_pct':metric(performance.get('money_weighted_return',{}).get('value_pct'),'% annualized')}
    risk={k:metric(v,'ratio' if k in ('beta','sharpe_zero_rf','sortino_zero_rf') else 'sessions' if k.endswith('_sessions') else '%') for k,v in performance.get('risk',{}).items()}
    risk.update(account);risk.update(historical)
    exposures={k:metric(allocation.get(k),'fraction') for k in ('top_three_weight','top_five_weight','equity_hhi','effective_equity_positions')}
    risk.update(exposures)
    views={name:{**base,'metrics':values} for name,values in [('portfolio_holdings',account),('portfolio_performance',historical),('portfolio_risk',risk),('portfolio_allocation',exposures)]}
    capability=jsonable_encoder({'scope':'portfolio:'+str(portfolio_id),'views':views},custom_encoder={Decimal:str})
    from backend.agents.graph import run as research
    from backend.agents.state import ResearchRequest,Limits
    request=ResearchRequest(question=question,market_mode=market_mode,cutoff=cutoff,domains=['risk'])
    if os.getenv('PORTFOLIO_LLM_ENABLED','false').lower()!='true':kwargs['limits']=Limits(llm_calls=0)
    result=research(engine,request,private_portfolio=capability,**kwargs)
    result.warnings.append('Private portfolio research is ephemeral; durable checkpoint/resume is unavailable for this runtime-only authorization capability.')
    return result
