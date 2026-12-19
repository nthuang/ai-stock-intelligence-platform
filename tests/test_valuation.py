from copy import deepcopy
import pytest
from pydantic import ValidationError
from backend.valuation_schemas import DCFRequest, ScenarioRequest


def assumptions(**changes):
    data=dict(method='fcff',currency='USD',valuation_date='2026-01-03T00:00:00Z',period_end='2025-12-31',
        basis='hypothetical',starting_cash_flow=100.,horizon=5,growth_rates=[0.],discount_rate=.1,
        discount_rate_kind='wacc',terminal_growth=0.,shares_outstanding=10.,
        bridge=dict(cash=20.,debt=70.,nonoperating_assets=0.,other_claims=0.),
        market_reference=dict(price=100.,currency='USD',as_of='2026-01-02T21:00:00Z',basis='hypothetical'))
    return {**data,**changes}


@pytest.mark.parametrize('change',[
    {'discount_rate_kind':'cost_of_equity'}, {'bridge':None}, {'terminal_growth':.1},
    {'discount_rate':0.}, {'shares_outstanding':0.}, {'starting_cash_flow':float('inf')},
    {'starting_cash_flow':True}, {'horizon':21}, {'growth_rates':[.1,.2]}, {'units':'millions'},
    {'valuation_date':'2026-01-03'}, {'period_end':'2026-02-01'},
    {'market_reference':dict(price=100.,currency='EUR',as_of='2026-01-02T21:00:00Z')},
    {'market_reference':dict(price=100.,currency='USD',as_of='2026-02-02T21:00:00Z')},
    {'method':'fcfe'}, {'starting_cash_flow':1e300},
])
def test_invalid_contracts(change):
    with pytest.raises(ValidationError):DCFRequest(**assumptions(**change))


def test_fcfe_contract_and_year_specific_growth():
    request=DCFRequest(**assumptions(method='fcfe',bridge=None,discount_rate_kind='cost_of_equity',growth_rates=[.1]*5))
    assert request.method=='fcfe' and len(request.growth_rates)==5
    with pytest.raises(ValidationError):
        ScenarioRequest(base=request,bear=request,bull=DCFRequest(**assumptions(currency='EUR',market_reference=None)))

from backend import valuation
from backend.valuation_schemas import SensitivityRequest, ReverseRequest, MultipleRequest, DividendRequest, MarginRequest


def test_dcf_perpetuity_identity_and_bridge():
    calc=valuation.dcf(DCFRequest(**assumptions()))
    assert calc.status=='ok'
    assert calc.values['enterprise_value']==pytest.approx(1000.)
    assert calc.values['equity_value']==pytest.approx(950.)
    assert calc.values['value_per_share']==pytest.approx(95.)
    assert calc.values['difference_from_reference_pct']==pytest.approx(-5.)
    assert calc.forecast[0]['present_value']==pytest.approx(100/1.1)
    assert calc.values['terminal_value']==pytest.approx(100/.1)
    assert calc.values['present_value_terminal']==pytest.approx(1000/1.1**5)


def test_fcfe_no_double_count_and_path():
    calc=valuation.dcf(DCFRequest(**assumptions(method='fcfe',bridge=None,discount_rate_kind='cost_of_equity',horizon=2,growth_rates=[.1,-.2])))
    assert [r['cash_flow'] for r in calc.forecast]==pytest.approx([110,88])
    assert calc.values['enterprise_value'] is None
    assert calc.values['equity_value']==pytest.approx(110/1.1+88/1.1**2+880/1.1**2)


def test_negative_cash_flow_and_equity():
    missing=valuation.dcf(DCFRequest(**assumptions(starting_cash_flow=-100.)))
    assert missing.status=='unavailable' and missing.forecast[0]['cash_flow']==-100.
    calc=valuation.dcf(DCFRequest(**assumptions(bridge=dict(cash=0.,debt=2000.,nonoperating_assets=0.,other_claims=10.))))
    assert calc.values['equity_value']==pytest.approx(-1010.)
    assert any('Negative modeled equity' in w for w in calc.warnings)


def test_scenarios_and_sensitivity_invalid_cells():
    base=DCFRequest(**assumptions())
    bull=DCFRequest(**assumptions(growth_rates=[.1]))
    bear=DCFRequest(**assumptions(growth_rates=[-.1]))
    cases=valuation.scenarios(ScenarioRequest(base=base,bull=bull,bear=bear))
    assert cases['probabilities'] is None
    assert cases['scenarios']['bull']['values']['value_per_share']>95>cases['scenarios']['bear']['values']['value_per_share']
    grid=valuation.sensitivity(SensitivityRequest(base=base,axis='terminal_growth',growth_values=[0.,.1],discount_rates=[.1,.2]))
    assert grid['matrix'][0][0]['value_per_share']==pytest.approx(95.)
    assert grid['matrix'][0][1]['status']=='invalid' and grid['matrix'][0][1]['value_per_share'] is None
    assert grid['matrix'][1][0]['value_per_share']<95
    with pytest.raises(ValidationError):SensitivityRequest(base=base,axis='forecast_growth',growth_values=[.1]*10,discount_rates=[.1])


def test_reverse_dcf_round_trip_and_no_solution():
    base=DCFRequest(**assumptions(growth_rates=[.073]))
    price=valuation.dcf(base).values['value_per_share']
    body=base.model_dump();body['market_reference']['price']=price
    solved=valuation.reverse_dcf(ReverseRequest(base=DCFRequest(**body)))
    assert solved.status=='ok' and solved.values['converged']
    assert solved.values['implied_growth']==pytest.approx(.073,abs=1e-7)
    assert abs(solved.values['residual_error'])<=1e-6
    missing=valuation.reverse_dcf(ReverseRequest(base=base,lower_growth=.5,upper_growth=1.))
    assert missing.status=='unavailable' and missing.values['implied_growth'] is None
    limited=valuation.reverse_dcf(ReverseRequest(base=DCFRequest(**body),max_iterations=1))
    assert not limited.values['converged']


def test_multiples_dividends_and_margin_of_safety():
    context={k:v for k,v in assumptions().items() if k in ('currency','valuation_date','period_end','market_reference','basis')}
    pe=valuation.multiple_valuation(MultipleRequest(**context,method='pe',metric_value=5.,multiple=20.))
    assert pe.values['value_per_share']==100.
    ev=valuation.multiple_valuation(MultipleRequest(**context,method='ev_ebitda',metric_value=100.,multiple=10.,shares_outstanding=10.,bridge=assumptions()['bridge']))
    assert ev.values['value_per_share']==95.
    assert valuation.multiple_valuation(MultipleRequest(**context,method='pe',metric_value=-2.,multiple=10.)).status=='unavailable'
    ddm=valuation.dividend_discount(DividendRequest(**context,annual_dividend_per_share=2.,dividend_growth=.03,cost_of_equity=.1))
    assert ddm.values['value_per_share']==pytest.approx(2.06/.07)
    margin=valuation.margin_of_safety(MarginRequest(intrinsic_value=100.,desired_discount=.2,market_price=80.,currency='USD'))
    assert margin.values['threshold_price']==80.
    assert margin.values['market_discount_to_value_pct']==pytest.approx(20.)
    assert margin.values['difference_from_market_pct']==pytest.approx(25.)


def test_terminal_concentration_zero_dividend_and_fcfe_bridge_rejected():
    calc=valuation.dcf(DCFRequest(**assumptions(horizon=1,terminal_growth=.03)))
    assert calc.values['terminal_value_fraction']>.75
    assert any('75%' in warning for warning in calc.warnings)
    context={k:v for k,v in assumptions().items() if k in ('currency','valuation_date','period_end')}
    assert valuation.dividend_discount(DividendRequest(**context,annual_dividend_per_share=0.,dividend_growth=.02,cost_of_equity=.1)).status=='unavailable'
    with pytest.raises(ValidationError):DividendRequest(**context,annual_dividend_per_share=1.,dividend_growth=.1,cost_of_equity=.1)
    with pytest.raises(ValidationError):MultipleRequest(**context,method='pe',metric_value=1.,multiple=10.,shares_outstanding=1.)

from sqlalchemy import create_engine
from backend.migrations import upgrade
from backend.financial_demo import seed
from backend.valuation_inputs import prepare
from backend.agents.state import ResearchRequest,ResearchState,Limits
from backend.agents.supervisor import plan
from backend.agents.graph import run
from backend.agents.tools import ToolRegistry
from backend.agents.framework_tools import scoped_tools
from backend.agents.budgets import Budget
from backend.agents.validation import validate_findings
from backend.agents.cache import key_for


@pytest.fixture
def database(tmp_path):
    engine=create_engine('sqlite:///'+str(tmp_path/'valuation.sqlite'))
    upgrade(engine);seed(engine)
    yield engine
    engine.dispose()


def test_stored_inputs_provenance_and_no_false_fcff(database):
    prepared=prepare(database,'DEMO',period='annual')
    assert prepared['synthetic'] and prepared['status']=='ok'
    assert prepared['candidates']['revenue']['sources']
    assert prepared['candidates']['cfo_minus_capex']['value'] is not None
    assert prepared['fcff'] is None and prepared['fcfe'] is None
    assert prepared['candidates']['net_borrowing']['value'] is None
    from datetime import datetime,timezone
    before=prepare(database,'DEMO',cutoff=datetime(1999,1,1,tzinfo=timezone.utc))
    assert before['status']=='unavailable' and before['market_reference'] is None
    assert all(c['classification']=='unavailable' for c in before['candidates'].values())


def test_fundamental_dcf_scope_evidence_and_cache(database):
    request=ResearchRequest(question='Analyze DEMO DCF valuation',companies=['DEMO'],cutoff='2026-01-03T00:00:00Z',valuation=assumptions())
    planned=plan(database,request)
    assert planned.domains==['fundamental']
    state=ResearchState(request=request,plan=planned,analysis_cutoff=request.cutoff,limits=Limits())
    registry=ToolRegistry(database,state,Budget(Limits()))
    assert 'valuation_dcf' in scoped_tools(registry,'fundamental') and 'valuation_dcf' not in scoped_tools(registry,'technical')
    with pytest.raises(ValueError):registry.execute('technical',{'name':'valuation_dcf','companies':['DEMO']})
    with pytest.raises(ValueError):registry.execute('fundamental',{'name':'valuation_dcf','companies':['AAPL']})
    with pytest.raises(ValueError):registry.execute('fundamental',{'name':'valuation_dcf','companies':['DEMO'],'growth':1.})
    report=run(database,request)
    item=next(e for e in report.evidence if e.metric=='valuation_value_per_share')
    assert item.value==pytest.approx(95.) and item.kind=='hypothetical'
    assert item.provenance['assumptions']['discount_rate']==.1
    assert any('Hypothetical valuation' in f.text for a in report.analysts for f in a.findings)
    accepted,rejected=validate_findings([{'evidence_id':item.id,'company':'DEMO','interpretation':'profitable'}],[item],'fundamental','groq')
    assert not accepted and rejected
    assert report.usage.llm_calls==report.usage.news_calls==0
    changed=report.model_copy(deep=True)
    changed.request.valuation=DCFRequest(**assumptions(growth_rates=[.1]))
    assert key_for(report)!=key_for(changed)


def test_missing_assumptions_and_provider_free_lessons(database):
    report=run(database,{'question':'Analyze DEMO DCF valuation','companies':['DEMO']})
    assert any(r.name=='valuation_inputs' for r in report.results)
    assert all(e.value is None for e in report.evidence if e.metric.startswith('valuation_'))
    report=run(database,{'question':'Explain how discounted cash flow works'})
    assert report.status=='direct' and report.usage.llm_calls==0
    assert 'DCF' in report.direct_answer['answer']


def test_candidate_lineage_preserves_input_periods(database):
    data = prepare(database, 'DEMO')
    revenue = data['candidates']['revenue']
    assert revenue['input_periods']
    assert revenue['input_periods'][0]['unit'] == revenue['unit']
    assert data['candidates']['cfo_minus_capex']['sources']


@pytest.fixture
def valuation_client(database, monkeypatch):
    from backend import main
    from fastapi.testclient import TestClient
    monkeypatch.setattr(main, 'engine', database)
    monkeypatch.setenv('DEPLOYMENT_MODE', 'local')
    with TestClient(main.app) as client:
        yield client


def test_valuation_http_contracts(valuation_client):
    client = valuation_client
    result = client.post('/valuation/dcf', json=assumptions())
    assert result.status_code == 200
    assert result.json()['values']['value_per_share'] == pytest.approx(95.)
    for change in ({'basis': 'reported_financial'}, {'discount_rate': 0}, {'discount_rate_kind': 'cost_of_equity'}):
        assert client.post('/valuation/dcf', json=assumptions(**change)).status_code == 422
    assert client.post('/valuation/scenarios', json={k: assumptions() for k in ('bull','base','bear')}).status_code == 200
    assert client.post('/valuation/sensitivity', json=dict(base=assumptions(), axis='terminal_growth', growth_values=[0.,.1], discount_rates=[.1])).json()['matrix'][0][1]['status'] == 'invalid'
    assert client.post('/valuation/reverse-dcf', json={'base':assumptions()}).status_code == 200


def test_valuation_input_http_scope_and_cutoff(valuation_client):
    client = valuation_client
    assert client.get('/valuation/DEMO/inputs').json()['fcff'] is None
    assert client.get('/valuation/UNKNOWN/inputs').status_code == 422
    for cutoff in ('2020-01-01', '2099-01-01T00:00:00Z'):
        assert client.get('/valuation/DEMO/inputs', params={'cutoff':cutoff}).status_code == 422
    data = client.get('/valuation/DEMO/inputs', params={'cutoff':'1999-01-01T00:00:00Z'}).json()
    assert data['status'] == 'unavailable' and data['market_reference'] is None
    assert client.post('/compare', json={'companies':['DEMO','UNKNOWN']}).status_code == 422


def test_public_demo_calculation_and_restrictions(valuation_client, monkeypatch):
    monkeypatch.setenv('DEPLOYMENT_MODE', 'public_demo')
    monkeypatch.setattr('backend.access.demo_request_allowed', lambda address: True)
    assert valuation_client.post('/valuation/dcf', json=assumptions()).status_code == 200
    assert valuation_client.post('/watchlist', json={'ticker':'AAPL'}).status_code == 403


def test_remaining_calculation_endpoints(valuation_client):
    context = {k:v for k,v in assumptions().items() if k in ('currency','valuation_date','period_end','basis','market_reference')}
    cases = [
        ('multiples', dict(**context, method='pe', metric_value=5., multiple=20.), 'value_per_share', 100.),
        ('multiples', dict(**context, method='ev_ebitda', metric_value=100., multiple=10., shares_outstanding=10., bridge=assumptions()['bridge']), 'value_per_share', 95.),
        ('dividend-discount', dict(**context, annual_dividend_per_share=2., dividend_growth=0., cost_of_equity=.1), 'value_per_share', 20.),
    ]
    for path, body, key, expected in cases:
        response = valuation_client.post('/valuation/'+path, json=body)
        assert response.status_code == 200
        assert response.json()['values'][key] == pytest.approx(expected)
    response = valuation_client.post('/valuation/margin-of-safety', json=dict(currency='USD',intrinsic_value=100.,desired_discount=.2,market_price=70.))
    assert response.status_code == 200
    assert response.json()['status'] == 'ok'
