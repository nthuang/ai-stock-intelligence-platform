from datetime import datetime,timezone
from decimal import Decimal
import json
import math
import sys
import numpy as np
import pytest
from sqlalchemy import create_engine
from backend.models import Base,StockPrice
from backend import portfolio as p
from backend.portfolio_performance import report,xirr
from backend.portfolio_allocation import report as allocation,Targets

UTC=timezone.utc


def test_portfolio_demo_export_is_stable_across_platforms(tmp_path, monkeypatch):
    monkeypatch.setenv('PYTHON_DOTENV_DISABLED', '1')
    from scripts import evaluate_portfolio_demo as demo

    output = tmp_path / 'portfolio.json'
    monkeypatch.setattr(sys, 'argv', ['evaluate_portfolio_demo', '--output', str(output)])
    exports = []
    for value in (4.718543742299515, 4.718543742299514):  # Linux and Windows
        def snapshot(cutoff, pct=value):
            return {'performance': {'money_weighted_return': {'value_pct': pct}}}

        monkeypatch.setattr(demo, 'snapshot', snapshot)
        demo.main()
        exports.append(output.read_bytes())
    assert exports[0] == exports[1]
    assert exports[0].endswith(b'\n') and b'\r' not in exports[0]
    performance = json.loads(exports[0])['snapshot']['performance']
    assert performance['money_weighted_return']['value_pct'] == 4.7185437423


def fixture(convention='start_of_day',missing=False):
    engine=create_engine('sqlite://');Base.metadata.create_all(engine)
    account=p.create(engine,{'name':'Hand-calculated flows','flow_convention':convention})
    rows=[('deposit','2026-01-02T00:00:00Z',None,'0','0','10000'),
        ('buy','2026-01-02T15:00:00Z','AAPL','10','100','0'),
        ('deposit','2026-01-05T00:00:00Z',None,'0','0','1000'),
        ('withdrawal','2026-01-06T00:00:00Z',None,'0','0','1000')]
    for index,(kind,stamp,ticker,q,price,cash) in enumerate(rows):p.append(engine,account['id'],{
        'kind':kind,'occurred_at':stamp,'ticker':ticker,'quantity':q,'price':price,'cash_amount':cash,
        'currency':'USD','idempotency_key':'transaction-'+str(index)})
    records=[]
    for day,price in [('2025-12-31',100),('2026-01-02',100),('2026-01-05',110),('2026-01-06',120)]:
        for ticker,value in [('AAPL',price),('SPY',100)]:
            if missing and ticker=='AAPL' and day=='2026-01-05':continue
            records.append({'ticker':ticker,'date':datetime.fromisoformat(day),'open':value,'high':value+1,'low':value-1,'close':value,'volume':1000})
    with engine.begin() as connection:connection.execute(StockPrice.__table__.insert(),records)
    return engine,account['id']


def test_external_flows_not_gains_and_twr_hand_calculation():
    engine,id=fixture();result=report(engine,id,cutoff=datetime(2026,1,7,tzinfo=UTC),window=20)
    assert result['initial_value']==0 and result['final_value']==10200
    assert result['net_external_flows']==10000 and result['investment_gain']==200
    expected=(11100/11000)*(10200/10100)-1
    assert result['time_weighted_return_pct']==pytest.approx(expected*100)
    assert result['series'][0]['daily_return_pct']==0
    assert result['risk']['beta'] is None and result['risk']['annualized_volatility_pct'] is None
    assert result['benchmark_return_pct']==0
    engine.dispose()


def test_unverified_flow_timing_withholds_twr_and_risk():
    engine,id=fixture('unverified');result=report(engine,id,cutoff=datetime(2026,1,7,tzinfo=UTC),window=20)
    assert result['final_value']==10200 and result['investment_gain']==200
    assert result['time_weighted_return_pct'] is None and not result['risk']
    assert result['money_weighted_return']['status']=='converged'
    engine.dispose()


def test_missing_prices_no_forward_fill_and_manual_split_history_unavailable():
    engine,id=fixture(missing=True);cutoff=datetime(2026,1,7,tzinfo=UTC)
    result=report(engine,id,cutoff=cutoff,window=20)
    assert result['series'][1]['value'] is None and result['time_weighted_return_pct'] is None
    assert result['money_weighted_return']['status']=='converged' # only known endpoints required
    p.append(engine,id,{'kind':'split','occurred_at':'2026-01-06T19:00:00Z','quantity':'2','ticker':'AAPL','currency':'USD','idempotency_key':'manual-split'})
    result=report(engine,id,cutoff=cutoff,window=20)
    assert result['time_weighted_return_pct'] is None and 'split' in result['reason']
    assert p.snapshot(engine,id,cutoff=cutoff)['positions'][0]['quantity']==20
    engine.dispose()


def test_xirr_bounded_convergence_and_ambiguous_signs():
    a=datetime(2025,1,1,tzinfo=UTC);b=datetime(2026,1,1,tzinfo=UTC)
    assert xirr([(a,-1000),(b,1100)])['value_pct']==pytest.approx(10,abs=1e-8)
    assert xirr([(a,-1000),(a,1000)])['value_pct'] is None
    assert xirr([(a,-1000),(datetime(2025,6,1,tzinfo=UTC),2000),(b,-500),(datetime(2027,1,1,tzinfo=UTC),1)])['value_pct'] is None
    assert xirr([(a,-1),(a.replace(hour=1),1000000)])['value_pct'] is None


def test_exchange_cutoff_offset_at_year_boundary_never_uses_future_close():
    from backend.screening import closed_session
    assert str(closed_session(datetime.fromisoformat('2026-01-01T08:00:00+14:00')))=='2025-12-30'
    assert str(closed_session(datetime.fromisoformat('2026-01-01T12:00:00+14:00')))=='2025-12-31'


def test_intraday_sale_before_cash_inflow_cannot_use_start_of_day_denominator():
    engine=create_engine('sqlite://');Base.metadata.create_all(engine);account=p.create(engine,{'name':'Flow timing counterexample'})
    for index,values in enumerate([
        {'kind':'deposit','occurred_at':'2026-01-02T00:00:00Z','cash_amount':'1000'},
        {'kind':'buy','occurred_at':'2026-01-02T15:00:00Z','ticker':'AAPL','quantity':'5','price':'100'},
        {'kind':'sell','occurred_at':'2026-01-05T14:00:00Z','ticker':'AAPL','quantity':'5','price':'110'},
        {'kind':'deposit','occurred_at':'2026-01-05T15:00:00Z','cash_amount':'1000'}]):
        p.append(engine,account['id'],{**values,'currency':'USD','idempotency_key':'timing-example-'+str(index)})
    with engine.begin() as connection:
        connection.execute(StockPrice.__table__.insert(),[{'ticker':'AAPL','date':datetime(2026,1,day),'open':price,'high':price+1,'low':price-1,'close':price,'volume':1000} for day,price in [(2,100),(5,110)]])
    result=report(engine,account['id'],cutoff=datetime(2026,1,6,tzinfo=UTC),window=20)
    assert result['investment_gain']==50 and result['final_value']==2050
    assert result['time_weighted_return_pct'] is None # 2.5% would use the wrong denominator; event-time chaining is not implemented
    engine.dispose()


def test_allocation_unknown_sector_and_explicit_targets():
    engine,id=fixture();cutoff=datetime(2026,1,7,tzinfo=UTC)
    result=allocation(engine,id,cutoff=cutoff,window=20,targets={'weights':{'AAPL':'0.5','CASH':'0.5'}})
    assert result['weights']['AAPL']==pytest.approx(Decimal(2)/Decimal(17),abs=Decimal('1e-27'))
    assert result['equity_hhi']==1 and result['effective_equity_positions']==1
    assert result['sector_allocation']['unknown_equities']==result['weights']['AAPL']
    assert result['user_target_differences']['AAPL']['hypothetical_amount']==pytest.approx(Decimal('3900'))
    assert result['holding_return_correlations']['AAPL']['AAPL'] is None
    with pytest.raises(ValueError):Targets(weights={'AAPL':'1.1'})
    with pytest.raises(ValueError):Targets(weights={'AAPL':.5,'CASH':.5})
    engine.dispose()


def test_actual_portfolio_risk_matches_realized_wealth_not_current_weight_backtest():
    from backend.market_calendar import year_schedule
    engine=create_engine('sqlite://');Base.metadata.create_all(engine);account=p.create(engine,{'name':'Risk fixture'})
    p.append(engine,account['id'],{'kind':'deposit','occurred_at':'2026-01-02T00:00:00Z','cash_amount':'20000','currency':'USD','idempotency_key':'deposit-risk'})
    p.append(engine,account['id'],{'kind':'buy','occurred_at':'2026-01-02T15:00:00Z','ticker':'AAPL','quantity':'100','price':'100','currency':'USD','idempotency_key':'purchase-risk'})
    days=year_schedule(2026).index[:41];records=[];values=[]
    for i,day in enumerate(days):
        close=100+i*.1+2*math.sin(i/3);values.append(10000+100*close)
        for ticker,price in [('AAPL',close),('SPY',100.)]:records.append({'ticker':ticker,'date':day.to_pydatetime(),'open':price,'high':price+1,'low':price-1,'close':price,'volume':1000})
    with engine.begin() as connection:connection.execute(StockPrice.__table__.insert(),records)
    cutoff=datetime.combine(days[-1].date(),datetime.max.time(),UTC)
    result=report(engine,account['id'],cutoff=cutoff,window=20)
    returns=np.diff(values)/np.array(values[:-1]);expected=np.std(returns[-20:],ddof=1)*np.sqrt(252)*100
    assert result['risk']['annualized_volatility_pct']==pytest.approx(expected)
    assert result['risk']['beta'] is None # zero benchmark variance
    assert result['risk']['max_drawdown_pct']<0 and result['risk']['max_drawdown_duration_sessions']>0
    engine.dispose()
