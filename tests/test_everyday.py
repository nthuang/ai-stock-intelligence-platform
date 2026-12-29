from datetime import datetime,timezone,timedelta,date
from types import SimpleNamespace
import pytest

from backend.market_calendar import quote_status
from backend.agents.coverage import verified_details,comparisons
from backend.agents.state import ToolResult
from backend.agents.validation import evidence_for


def status(quote,now):
    stamp=datetime.fromisoformat(quote+'Z')
    row={'payload':{'retrieved_at':stamp.isoformat(),'regularMarketTime':stamp.timestamp()},
         'expires_at':stamp.timestamp()+86400}
    return quote_status(row,datetime.fromisoformat(now+'Z'))


@pytest.mark.parametrize('quote,now,phase,freshness',[
 ('2026-03-06T21:00','2026-03-07T12:00','closed','current'),
 ('2026-03-06T21:00','2026-03-09T13:35','open','refresh required'),
 ('2026-03-06T21:00','2026-03-09T20:01','closed','stale'),
 ('2026-11-25T21:00','2026-11-26T16:00','closed','current'),
 ('2026-11-25T21:00','2026-11-27T18:01','closed','stale'),
 ('2026-11-27T17:55','2026-11-27T18:01','closed','stale'),
 ('2026-11-27T18:00','2026-11-29T19:00','closed','refresh required'),
 ('2026-11-27T18:00','2026-11-27T17:58','open','unavailable')])
def test_calendar(quote,now,phase,freshness):
    r=status(quote,now)
    assert (r['phase'],r['freshness'],r['eligible'])==(phase,freshness,freshness=='current')


def test_omissions_and_mixed_evidence():
    rows=[ToolResult(name='technical_summary',domain='technical',status='ok',
        data={'AAPL':{'latest':{'date':'2026-12-18','rsi_14':45.3}}}),
        ToolResult(name='financial_news',domain='news',status='ok',data={'AAPL':{'articles':[
        dict(title='Results',content='Quarterly earnings were released today.',published_date='2026-12-17')]}})]
    state=SimpleNamespace(plan=SimpleNamespace(companies=['AAPL'],domains=['technical','news']),
        request=SimpleNamespace(question='RSI and news'),evidence=evidence_for(rows))
    facts=verified_details(state,[])
    assert len(facts)==2 and all(f['origin']=='deterministic_fallback' for f in facts)
    assert 'earnings were released' in facts[1]['text']
    a=state.evidence[0].model_copy(update=dict(metric='revenue_growth_yoy',value=1.))
    b=a.model_copy(update=dict(metric='relative_return_pp',value=-1.))
    state.evidence=[a,b]
    mixed,conflicts=comparisons(state)
    assert mixed and not conflicts


def fiscal_cycle():
    rows=[]
    for i,(end,amount) in enumerate([('2025-03-31',20),('2025-06-30',55),('2025-09-30',80),
                                     ('2025-12-31',120),('2026-03-31',40)]):
        d=date.fromisoformat(end)
        stamp=datetime.combine(d+timedelta(days=20),datetime.min.time(),tzinfo=timezone.utc)
        rows.append(dict(id=str(i),ticker='ABC',provider='sec',concept='revenue',taxonomy='us-gaap',
            tag='Revenues',unit='USD',value=amount,start=date(d.year,1,1),end=d,
            period_kind=['quarter','ytd','ytd','annual','quarter'][i],accession='issuer-'+str(i),
            fiscal_period=['Q1','Q2','Q3','FY','Q1'][i],fiscal_year=d.year,form='10-K' if i==3 else '10-Q',
            accepted_at=stamp,available_at=stamp,retrieved_at=stamp,filed=stamp.date()))
    rows.insert(4,dict(rows[0],id='confirmed',accession='issuer-4',fiscal_year=2026,
                         filed=rows[4]['filed'],accepted_at=rows[4]['accepted_at'],available_at=rows[4]['available_at']))
    return rows


def test_fiscal_reconciliation():
    from backend.financial_data import period_rows
    rows=fiscal_cycle()
    cutoff=rows[-1]['available_at']
    q=period_rows(rows,cutoff,'quarterly')
    assert sum(x['value'] for x in q if x['end'].year==2025)==120
    assert next(x for x in q if x['end']==rows[3]['end'])['observation_ids']==['2','3']
    assert period_rows(rows,cutoff,'ttm')[-1]['value']==140
    assert period_rows(rows,cutoff-timedelta(seconds=1),'ttm')[-1]['value']==120


@pytest.mark.parametrize('change',[{'unit':'EUR'},{'form':'10-Q/A'},{'accepted_at':None},
    {'fiscal_year':2024},{'accession':'issuer-1'},{'tag':'SalesRevenueNet'},{'start':date(2025,1,2)}])
def test_incompatible_lineage(change):
    from backend.financial_data import period_rows
    rows=fiscal_cycle()
    rows[2].update(change)
    assert not [r for r in period_rows(rows,rows[-1]['available_at'],'ttm') if r['end'].year==2026]


def test_revised_comparative_prevents_cross_filing_subtraction():
    from backend.financial_data import period_rows
    rows=fiscal_cycle()
    rows.append(dict(rows[2],id='later',accession='other',fiscal_year=2026,value=91))
    assert not [r for r in period_rows(rows,rows[-1]['available_at'],'ttm') if r['end'].year==2026]


def test_unverified_return_is_a_separate_diagnostic():
    import pandas as pd
    from backend.quantitative import metrics
    from backend.market_calendar import year_schedule
    dates=year_schedule(2026).loc[:'2026-12-18'].index[-65:]
    rows=[dict(ticker=t,date=d,close=100+i+(30 if t=='NVDA' and d>=datetime(2026,11,23) else 0),volume=50)
          for t in ('NVDA','SPY') for i,d in enumerate(dates)]
    frame=pd.DataFrame(rows)
    out=metrics(frame,['NVDA'],'SPY')
    diag=out['data_quality'][0]['sensitivity']
    assert diag['n']==59 and diag['annualized_volatility_pct']<out['stocks'][0]['annualized_volatility_pct']
    assert out['stocks'][0]['return_observations']==60
    assert metrics(frame,['NVDA'],'SPY',window=10,sessions=5)['data_quality']==[]
    assert not metrics(frame,['NVDA'],'SPY',as_of='2026-11-20')['data_quality']


def test_preview_only_calendar_and_journal():
    from scripts.refresh_plan import preview
    assert preview(datetime.fromisoformat('2026-11-26T23:00:00Z'))==[]
    now=datetime.fromisoformat('2026-11-27T18:16:00Z')
    plan=preview(now,budget={'market':12})
    assert plan[0]['reason']=='due' and plan[1]['reason']=='waiting'
    assert all(not job['enabled'] for job in plan)
    assert preview(now,reserved=[plan[0]['key']])[0]['reason']=='review ambiguous attempt'
    assert preview(now,completed=[plan[0]['key']])[0]['reason']=='covered'
    assert preview(now)[0]['reason']=='budget unavailable'
    after=preview(now+timedelta(hours=3),include_research=True,budget={'research':5})
    assert after[-1]['reason']=='await evidence' and len(after)==7


def test_inactive_mail_route_and_secrets():
    import json
    from pathlib import Path
    flow=json.loads(Path('automation/n8n_workflow.json').read_text())
    assert not flow['active'] and flow['settings']['timezone']=='America/New_York'
    expected={'/ai-summary/latest?eligibility_only=true':'X-Research-Key',
              '/notifications/claim':'X-Notification-Key','/notifications/complete':'X-Notification-Key'}
    for n in flow['nodes']:
        assert not n.get('credentials')
        if n['type']=='n8n-nodes-base.httpRequest':
            p=n['parameters']
            assert p['url'].startswith('http://api:8000/')
            assert expected.pop(p['url'].removeprefix('http://api:8000'))==p['headerParameters']['parameters'][0]['name']
            assert not p['options']['redirect']['redirect']['followRedirects']
        if n['name']!='Record delivery':assert not n.get('retryOnFail')
    assert not expected
