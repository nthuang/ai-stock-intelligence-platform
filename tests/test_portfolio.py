from datetime import datetime,timezone
from decimal import Decimal
import pytest
from sqlalchemy import create_engine,select
from sqlalchemy.pool import StaticPool
from pydantic import ValidationError
from backend import portfolio as p
from backend.models import Base,PortfolioTransaction

DATE='2026-01-02T14:00:00Z'


def tx(kind,**kwargs):
    defaults={'kind':kind,'currency':'USD','occurred_at':DATE,'idempotency_key':'unique-key-0001'}
    if kind in ('deposit','withdrawal','dividend','fee'):defaults['cash_amount']='1000'
    return p.Transaction(**{**defaults,**kwargs})


@pytest.fixture
def database():
    engine=create_engine('sqlite://',poolclass=StaticPool,connect_args={'check_same_thread':False});Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


def test_decimal_fifo_partial_sales_fees_dividends_and_splits():
    transactions=[tx('deposit',cash_amount='10000'),tx('buy',ticker='AAPL',quantity='1.5',price='100',fees='1'),
        tx('buy',ticker='AAPL',quantity='2',price='120',fees='2'),tx('sell',ticker='AAPL',quantity='2',price='130',fees='1'),
        tx('dividend',ticker='AAPL',cash_amount='3'),tx('fee',cash_amount='2'),tx('split',ticker='AAPL',quantity='2')]
    result=p.book([t.model_dump(mode='json') for t in transactions])
    position=result['positions'][0]
    assert position['quantity']==3 and position['cost_basis']==Decimal('181.5')
    assert result['realized_pnl']==Decimal('47.5')
    assert result['cash']==Decimal('9867') and result['fees']==6 and result['dividends']==3
    assert position['average_cost']==Decimal('60.5')


@pytest.mark.parametrize('kwargs',[
    {'kind':'buy','ticker':'AAPL','quantity':'0','price':'100'},
    {'kind':'buy','ticker':'AAPL','quantity':0.1,'price':'100'},
    {'kind':'buy','ticker':'AAPL','quantity':'NaN','price':'100'},
    {'kind':'sell','ticker':'AAPL','quantity':'1','price':'100','cash_amount':'10'},
    {'kind':'deposit','cash_amount':'100','ticker':'AAPL'},
    {'kind':'dividend','cash_amount':'5'},
    {'kind':'split','ticker':'AAPL','quantity':'2','price':'10'},
    {'kind':'fee','cash_amount':'1','occurred_at':'2026-01-02'},
    {'kind':'deposit','cash_amount':'1','occurred_at':'2099-01-01T00:00:00Z'},
    {'kind':'short','quantity':'1'},
])
def test_invalid_contracts(kwargs):
    with pytest.raises(ValidationError):tx(**kwargs)


def test_idempotency_duplicates_preview_and_backdated_consistency(database):
    port=p.create(database,{'name':'Private FIFO'})
    first=p.append(database,port['id'],tx('deposit'))
    assert p.append(database,port['id'],tx('deposit'))['replayed']
    with pytest.raises(ValueError,match='different'):p.append(database,port['id'],tx('deposit',cash_amount='999'))
    with pytest.raises(ValueError,match='duplicate'):p.append(database,port['id'],tx('deposit',idempotency_key='different-key'))
    assert p.append(database,port['id'],tx('buy',ticker='AAPL',quantity='5',price='100',idempotency_key='trade-key-0001'),preview=True)['preview']
    with database.connect() as connection:assert len(p.transactions(connection,port['id']))==1
    p.append(database,port['id'],tx('buy',ticker='AAPL',quantity='5',price='100',idempotency_key='trade-key-0001'))
    with pytest.raises(ValueError,match='cash'):p.append(database,port['id'],tx('withdrawal',cash_amount='600',idempotency_key='withdraw-key',occurred_at='2026-01-02T14:01:00Z'))
    with pytest.raises(ValueError,match='holdings'):p.append(database,port['id'],tx('sell',ticker='AAPL',quantity='6',price='100',idempotency_key='oversell-key'))
    with pytest.raises(ValueError,match='cash'):p.append(database,port['id'],tx('fee',cash_amount='1',idempotency_key='backdated-key',occurred_at='2026-01-01T00:00:00Z'))
    state=p.snapshot(database,port['id'])
    assert state['total_value'] is None and state['cash']==500
    assert state['status']=='incomplete_prices'


def test_private_api_gate_decimal_strings_and_public_isolation(database,monkeypatch):
    from backend import main
    from fastapi.testclient import TestClient
    monkeypatch.setattr(main,'engine',database);monkeypatch.setenv('PORTFOLIO_API_KEY','test-only-portfolio-key');monkeypatch.setenv('DEPLOYMENT_MODE','local')
    client=TestClient(main.app);headers={'X-Portfolio-Key':'test-only-portfolio-key'}
    assert client.get('/portfolios').status_code==403
    assert client.get('/portfolios',headers={'X-Research-Key':'test-only-portfolio-key'}).status_code==403
    port=client.post('/portfolios',json={'name':'Private only'},headers=headers).json()
    response=client.post('/portfolios/'+port['id']+'/transactions',json=tx('deposit',cash_amount='123.0000000001').model_dump(mode='json'),headers=headers)
    assert response.status_code==200 and response.json()['resulting_book']['cash']=='123.0000000001'
    assert client.get('/portfolios/'+port['id'],headers=headers).status_code==200
    assert client.get('/portfolios/'+port['id']).status_code==403
    monkeypatch.setenv('DEPLOYMENT_MODE','public_demo')
    assert client.get('/portfolios',headers=headers).status_code==403
    assert client.post('/portfolios/'+port['id']+'/transactions',json=tx('deposit').model_dump(mode='json'),headers=headers).status_code==403
    # The public fixture remains available while every private DB operation is forbidden.
    monkeypatch.setattr(main,'engine',None)
    demo=client.get('/portfolio-demo')
    assert demo.status_code==200 and demo.json()['synthetic']
    assert 'Private only' not in demo.text and 'test-only-portfolio-key' not in demo.text


def test_owner_scope_and_single_currency(database):
    port=p.create(database,{'name':'Owner scoped'})
    with pytest.raises(LookupError):p.snapshot(database,port['id'],owner='different-owner')
    with pytest.raises(ValueError,match='currency'):p.append(database,port['id'],tx('deposit',currency='EUR'))
    p.append(database,port['id'],tx('deposit'))
    early=p.snapshot(database,port['id'],cutoff=datetime(2026,1,1,tzinfo=timezone.utc))
    assert early['cash']==0 and early['total_value']==0


def test_authorized_readonly_agent_private_scope_and_ephemeral_sse(database,monkeypatch):
    from backend import main
    from fastapi.testclient import TestClient
    from backend.agents.state import ResearchRequest,ResearchState,Plan,Limits
    from backend.agents.tools import ToolRegistry
    from backend.agents.budgets import Budget
    monkeypatch.setattr(main,'engine',database);monkeypatch.setenv('PORTFOLIO_API_KEY','test-private-key');monkeypatch.setenv('DEPLOYMENT_MODE','local')
    monkeypatch.setenv('RESEARCH_LLM_ENABLED','true');monkeypatch.setenv('DATA_MODE','live');monkeypatch.setenv('GROQ_API_KEY','fixture-not-real')
    monkeypatch.setenv('PORTFOLIO_LLM_ENABLED','false');monkeypatch.setenv('RESEARCH_CHECKPOINTS_ENABLED','true')
    port=p.create(database,{'name':'Private aggregate'});p.append(database,port['id'],tx('deposit'))
    client=TestClient(main.app);url='/portfolios/'+port['id']+'/research';headers={'X-Portfolio-Key':'test-private-key'}
    assert client.post(url,json={}).status_code==403
    response=client.post(url,json={},headers=headers)
    assert response.status_code==200
    state=response.json();assert state['plan']['domains']==['risk'] and state['evidence']
    assert all(e['company']=='portfolio:'+port['id'] for e in state['evidence'])
    assert state['usage']['llm_calls']==0 and state['results'][0]['name']=='portfolio_risk'
    assert any('ephemeral' in warning for warning in state['warnings'])
    assert 'test-private-key' not in response.text and 'fixture-not-real' not in response.text
    stream=client.post(url+'/stream',json={},headers=headers)
    assert stream.status_code==200 and 'research_completed' in stream.text and '"durable":false' in stream.text
    with database.connect() as connection:assert len(p.transactions(connection,port['id']))==1
    # Public research contracts cannot manufacture a runtime authorization capability.
    assert client.post('/research/analyze',json={'question':'Show holdings','private_portfolio':{'scope':port['id']}}).status_code in (403,422)
    request=ResearchRequest(question='Analyze risk',companies=['AAPL'],domains=['risk'])
    ordinary=ResearchState(request=request,plan=Plan(route='workflow',companies=['AAPL'],domains=['risk'],objective='Risk',reason='Fixture'),analysis_cutoff=datetime.now(timezone.utc),limits=Limits())
    registry=ToolRegistry(database,ordinary,Budget(ordinary.limits))
    with pytest.raises(ValueError,match='server-authorized'):registry.validate_call('risk',{'name':'portfolio_holdings','companies':['AAPL']})
    other=p.create(database,{'name':'Other owner'},owner='different-owner')
    assert client.get('/portfolios/'+other['id'],headers=headers).status_code==404
    assert client.post('/portfolios/'+other['id']+'/research/stream',json={},headers=headers).status_code==404
