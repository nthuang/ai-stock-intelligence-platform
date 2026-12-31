from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import copy
import pytest
from sqlalchemy import create_engine, select, text
from backend.financial_data import normalize, select_versions, period_rows, filing_time, cik_for
from backend.financial_demo import fixture
from backend.fundamentals import calculate, report
from backend.models import Base, FinancialObservation, FinancialRefresh, FinancialCompany
from backend.financial_ingestion import persist, refresh_company
from backend.migrations import upgrade

UTC=timezone.utc
NOW=datetime(2026,3,1,tzinfo=UTC)


def sec_fixture():
    entries=[]
    for end,value in [('2024-12-31',100),('2025-03-31',220),('2025-06-30',360),('2025-09-30',520)]:
        entries.append(dict(start='2024-10-01',end=end,val=value,accn='0000000001-25-000001',filed='2025-11-01',form='10-K',fy=2025,fp='FY'))
    return {'cik':1,'entityName':'Synthetic SEC Test', 'facts':{'us-gaap':{
        'RevenueFromContractWithCustomerExcludingAssessedTax':{'units':{'USD':entries}},
        'NetCashProvidedByUsedInOperatingActivities':{'units':{'USD':entries}},
        'PaymentsToAcquirePropertyPlantAndEquipment':{'units':{'USD':[dict(e,val=e['val']/10) for e in entries]}}}}}, {
        'cik':'0000000001','name':'Synthetic SEC Test','sic':'3571','filings':{'recent':{
            'accessionNumber':['0000000001-25-000001'],'filingDate':['2025-11-01'],
            'acceptanceDateTime':['2025-11-01T14:00:00Z'],'reportDate':['2025-09-30'],'form':['10-K']}}}


def test_reported_liabilities_are_not_debt_or_equity():
    facts, sub = sec_fixture()
    entry = dict(end='2025-09-30', val=456, accn='0000000001-25-000001', filed='2025-11-01', form='10-K')
    facts['facts']['us-gaap']['Liabilities'] = {'units':{'USD':[entry]}}
    _, _, rows = normalize('TEST', '0000000001', facts, sub, NOW)
    metrics = calculate(rows, period='annual', cutoff=NOW)['metrics']
    assert metrics['liabilities']['value'] == 456
    assert metrics['liabilities']['observation_ids']
    assert metrics['total_debt']['value'] is None
    assert metrics['equity']['value'] is None


@pytest.mark.parametrize('mode', ['retry', 'ambiguous', 'throttle', 'wrong_issuer', 'budget'])
def test_facts_pilot_bounds_and_stops(mode, tmp_path, monkeypatch):
    import httpx
    import json
    from backend.models import FinancialBudget
    from scripts.approved_pilot import run_facts, PILOT_CIKS
    engine = create_engine('sqlite://')
    Base.metadata.create_all(engine)
    monkeypatch.setenv('DATA_MODE','live')
    monkeypatch.setenv('SEC_DAILY_REQUEST_LIMIT', '30')
    monkeypatch.setenv('SEC_USER_AGENT','Synthetic test contact@example.test')
    day = datetime.now(UTC).strftime('sec:%Y-%m-%d')
    if mode == 'budget':
        with engine.begin() as c:
            c.execute(FinancialBudget.__table__.insert().values(key=day,requests=30,last_request=0))
    output = tmp_path / 'facts.json'
    calls = []
    def fetch(url, headers):
        calls.append(url)
        if mode == 'throttle':
            raise httpx.HTTPStatusError('stop', request=httpx.Request('GET',url), response=httpx.Response(403))
        if mode == 'retry' and len(calls) == 1:
            raise httpx.ReadTimeout('timeout')
        if 'company_tickers' in url:
            mapping = {t:dict(ticker=t,cik_str=int(c)) for t,c in PILOT_CIKS.items()}
            if mode == 'ambiguous':
                mapping['duplicate'] = mapping['MSFT']
            return mapping
        payload = sec_fixture()[0 if 'companyfacts' in url else 1]
        payload['cik'] = 1 if mode == 'wrong_issuer' else int(url.split('CIK')[1][:10])
        return payload
    if mode == 'retry':
        run_facts(engine, output, fetch=fetch, sleep=lambda _:None)
        assert len(set(calls)) == 7
    else:
        with pytest.raises(RuntimeError, match='SEC pilot stopped'):
            run_facts(engine, output, fetch=fetch, sleep=lambda _:None)
    data = json.loads(output.read_text())
    assert 'contact@example.test' not in output.read_text()
    assert data['logical_reads'] == len(set(calls))
    assert data['physical_attempts'] == len(calls) == dict(retry=8, ambiguous=1, throttle=1, wrong_issuer=2, budget=0)[mode]
    with engine.connect() as c:
        assert c.scalar(select(FinancialBudget.requests).where(FinancialBudget.key==day)) == (30 if mode=='budget' else len(calls))


def test_mapping_normalization_fiscal_quarters_and_ttm():
    facts,sub=sec_fixture()
    company,filings,rows=normalize('TEST','0000000001',facts,sub,NOW)
    assert company['cik']=='0000000001' and len(filings)==1
    assert cik_for('test',{'0':{'ticker':'TEST','cik_str':1}})=='0000000001'
    assert cik_for('BAD',{}) is None
    q=period_rows(rows,NOW,'quarterly')
    revenue=sorted([r for r in q if r['concept']=='revenue'],key=lambda r:r['end'])
    assert [r['value'] for r in revenue]==[100,120,140,160]
    assert revenue[1]['start']==date(2025,1,1)
    assert revenue[-1]['derived']
    ttm=[r for r in period_rows(rows,NOW,'ttm') if r['concept']=='revenue']
    assert ttm[-1]['value']==520
    assert '000000000125000001' in rows[0]['source_url']
    assert all(r['available_at']==datetime(2025,11,1,14,tzinfo=UTC) for r in rows)


def test_cutoff_and_conservative_acceptance():
    assert filing_time(date(2025,1,2))==datetime(2025,1,3,5,tzinfo=UTC)
    assert filing_time(date(2025,7,2),'2025-07-02T16:30:00')==datetime(2025,7,2,20,30,tzinfo=UTC)
    facts,sub=sec_fixture();_,_,rows=normalize('TEST','0000000001',facts,sub,NOW)
    assert select_versions(rows,datetime(2025,11,1,13,tzinfo=UTC))==[]
    assert len(select_versions(rows,datetime(2025,11,1,14,tzinfo=UTC)))==12
    sub['filings']['recent'].pop('acceptanceDateTime')
    _,_,rows=normalize('TEST','0000000001',facts,sub,NOW)
    assert select_versions(rows,datetime(2025,11,1,23,tzinfo=UTC))==[]


def test_restatements_duplicates_units_and_conflicts():
    facts,sub=sec_fixture();_,_,rows=normalize('TEST','0000000001',facts,sub,NOW)
    old=rows[0];new={**old,'id':'new','value':Decimal(999),'accession':'0000000001-26-000001','available_at':datetime(2026,2,1,tzinfo=UTC)}
    assert next(r for r in select_versions([old,new],datetime(2026,1,1,tzinfo=UTC)) if r['id']==old['id'])['value']==100
    assert select_versions([old,new],NOW)[0]['value']==999
    assert select_versions([new,{**new,'id':'conflict','value':Decimal(998)}],NOW)==[]
    assert select_versions([{**old,'unit':'EUR'}],NOW)==[]
    for concept in facts['facts']['us-gaap'].values():
        concept['units']['USD']*=2
    assert len(normalize('TEST','0000000001',facts,sub,NOW)[2])==len(rows)


def test_incompatible_cumulative_and_eps_never_subtracted():
    facts,sub=sec_fixture();_,_,rows=normalize('TEST','0000000001',facts,sub,NOW)
    for row in rows:
        if row['end']==date(2025,3,31):row['accession']='0000000001-25-000002'
    quarters=period_rows(rows,NOW,'quarterly')
    assert not any(r['end']==date(2025,3,31) for r in quarters)
    eps=[{**r,'concept':'eps_diluted','tag':'EarningsPerShareDiluted','unit':'USD/shares'} for r in rows if r['concept']=='revenue']
    assert len(period_rows(eps,NOW,'quarterly'))==1  # only directly reported Q1 EPS


def test_metric_formulas_negative_denominators_and_missing():
    _,_,rows=fixture()
    result=calculate(rows,period='annual',cutoff=NOW)
    m=result['metrics']
    assert m['net_margin']['value']==20
    assert m['free_cash_flow']['value']==402_000_000
    assert m['total_debt']['value']==200_000_000
    assert m['current_ratio']['value']==2
    assert m['roe']['value']==pytest.approx(402_000_000/1_350_000_000*100)
    assert m['revenue_growth_yoy']['value']==pytest.approx((2_010_000_000/1_610_000_000-1)*100)
    assert m['roic']['value'] is None and m['market_cap']['value'] is None
    assert m['net_margin']['observation_ids']
    broken=[{**r,'value':Decimal(-1)} if r['concept']=='equity' else r for r in rows]
    assert calculate(broken,period='annual',cutoff=NOW)['metrics']['debt_to_equity']['value'] is None
    assert calculate([],cutoff=NOW)['metrics']['revenue']['value'] is None


def test_valuation_uses_ttm_and_current_dated_snapshot():
    _,_,rows=fixture()
    market={'currency':'USD','regularMarketPrice':100,'sharesOutstanding':10_000_000,'regularMarketTime':NOW.timestamp()}
    result=calculate(rows,period='quarterly',cutoff=NOW,market=market)
    assert result['metrics']['market_cap']['value']==1_000_000_000
    assert result['metrics']['trailing_pe']['value']==pytest.approx(1_000_000_000/402_000_000)
    assert result['metrics']['price_to_free_cash_flow']['value']==pytest.approx(1_000_000_000/402_000_000)
    bad=[{**r,'value':Decimal(-100)} if r['concept']=='net_income' else r for r in rows]
    assert calculate(bad,cutoff=NOW,market=market)['metrics']['trailing_pe']['value'] is None
    assert calculate(rows,cutoff=NOW,market={**market,'currency':'EUR'})['metrics']['market_cap']['value'] is None
    assert calculate(rows,cutoff=NOW,market=market,financial_industry=True)['metrics']['ev_ebitda']['status']=='not_applicable'


def test_ttm_never_double_counts_or_bridges_missing_quarters():
    _,_,rows=fixture();rows=[r for r in rows if r['period_kind']!='annual']
    q=period_rows(rows,NOW,'ttm')
    assert next(r for r in q if r['concept']=='revenue' and r['end']==date(2025,12,31))['value']==2_010_000_000
    missing=[r for r in rows if not (r['concept']=='revenue' and r['end']==date(2025,6,30))]
    assert not any(r['concept']=='revenue' and r['end']==date(2025,12,31) for r in period_rows(missing,NOW,'ttm'))


def test_refresh_cache_failure_offline_and_persistence(monkeypatch):
    engine=create_engine('sqlite://');Base.metadata.create_all(engine)
    monkeypatch.setenv('DATA_MODE','live');monkeypatch.setenv('SEC_USER_AGENT','Market Observatory contact@example.test')
    facts,sub=sec_fixture();calls=[]
    def fetch(url,headers):
        calls.append(url)
        return {'0':{'ticker':'TEST','cik_str':1}} if 'company_tickers' in url else facts if 'companyfacts' in url else sub
    assert refresh_company(engine,'TEST',now=NOW,fetch=fetch,sleep=lambda _:None)['status']=='ok'
    assert len(calls)==3
    assert refresh_company(engine,'TEST',now=NOW,fetch=fetch,sleep=lambda _:None)['cache_hit']
    assert len(calls)==3
    def fail(*args):raise RuntimeError('private error')
    assert refresh_company(engine,'TEST',now=NOW+timedelta(days=2),fetch=fail,sleep=lambda _:None)['status']=='provider_error'
    with engine.connect() as c:assert len(c.execute(select(FinancialObservation.id)).all())==12
    monkeypatch.setenv('DATA_MODE','demo')
    assert refresh_company(engine,'TEST',fetch=fail)['status']=='disabled_offline'
    data=report(engine,'TEST',now=NOW+timedelta(days=2))
    assert data['status']=='stale' and data['metrics']['revenue']['value']==520


def test_versioned_migrations_fresh_baseline_and_drift():
    from backend.migrations.v001_baseline import Base as Old
    engine=create_engine('sqlite://')
    assert upgrade(engine)==4
    assert upgrade(engine)==4
    baseline=create_engine('sqlite://');Old.metadata.create_all(baseline)
    assert upgrade(baseline)==4
    bad=create_engine('sqlite://');Old.metadata.create_all(bad)
    with bad.begin() as c:c.execute(text('ALTER TABLE stock_prices ADD COLUMN unexpected TEXT'))
    with pytest.raises(RuntimeError,match='Incompatible columns'):upgrade(bad)
    from sqlalchemy import inspect
    assert 'schema_revisions' not in inspect(bad).get_table_names()


def test_sec_pacing_persists_across_connections(monkeypatch):
    from types import SimpleNamespace
    from backend import financial_ingestion as api
    engine = create_engine('sqlite://')
    Base.metadata.create_all(engine)
    clock = [NOW.timestamp()]
    sent = []
    def advance(seconds):
        clock[0] += seconds
    def send(url, headers):
        sent.append(clock[0])
        return {'ok': True}
    monkeypatch.setattr(api, 'time', SimpleNamespace(time=lambda: clock[0]))
    for key in ['mapping', 'facts', 'facts', 'submissions']:
        with engine.connect() as c:
            api.cached_sec(c, key, 'fixture', NOW, fetch=send, sleep=advance)
    assert len(sent) == 3
    assert [b-a for a,b in zip(sent,sent[1:])] == pytest.approx([.55,.55])


def test_sec_budget_rate_limit_and_bounded_retries(monkeypatch):
    import httpx
    from backend.models import FinancialBudget,FinancialCache
    from backend.financial_ingestion import cached_sec
    engine=create_engine('sqlite://');Base.metadata.create_all(engine)
    monkeypatch.setenv('DATA_MODE','live');monkeypatch.setenv('SEC_USER_AGENT','Synthetic test contact@example.test')
    attempts=[];delays=[]
    def timeout(url,headers):
        attempts.append(url);raise httpx.ReadTimeout('timeout')
    assert refresh_company(engine,'TEST',now=NOW,fetch=timeout,sleep=delays.append)['status']=='provider_error'
    assert len(attempts)==3
    with engine.connect() as c:assert c.scalar(select(FinancialBudget.requests).where(FinancialBudget.key=='sec:2026-03-01'))==3
    assert 1 in delays and 2 in delays
    def limited(url,headers):
        raise httpx.HTTPStatusError('rate',request=httpx.Request('GET',url),response=httpx.Response(429))
    assert refresh_company(engine,'OTHER',now=NOW,fetch=limited,sleep=lambda _:None)['status']=='provider_error'
    assert refresh_company(engine,'THIRD',now=NOW,fetch=lambda *a:pytest.fail('Cooldown bypassed'))['status']=='rate_limited'


def test_persistent_cache_survives_engine_recreation(tmp_path,monkeypatch):
    path='sqlite:///'+str(tmp_path/'financial.db')
    database=create_engine(path);Base.metadata.create_all(database)
    monkeypatch.setenv('DATA_MODE','live');monkeypatch.setenv('SEC_USER_AGENT','Synthetic test contact@example.test')
    facts,sub=sec_fixture()
    def fetch(url,headers):return {'0':{'ticker':'TEST','cik_str':1}} if 'company_tickers' in url else facts if 'companyfacts' in url else sub
    assert refresh_company(database,'TEST',now=NOW,fetch=fetch,sleep=lambda _:None)['status']=='ok'
    database.dispose();database=create_engine(path)
    assert refresh_company(database,'TEST',now=NOW,fetch=lambda *a:pytest.fail('Unnecessary network'))['cache_hit']
    database.dispose()


def test_unknown_partial_schema_and_missing_index_are_refused():
    from backend.migrations.v001_baseline import Base as Old
    from sqlalchemy import inspect
    engine=create_engine('sqlite://')
    with engine.begin() as c:c.execute(text('CREATE TABLE unknown (id INTEGER)'))
    with pytest.raises(RuntimeError,match='Unknown'):upgrade(engine)
    engine=create_engine('sqlite://');Old.metadata.create_all(engine)
    with engine.begin() as c:c.execute(text('DROP INDEX ix_stock_prices_ticker'))
    with pytest.raises(RuntimeError,match='indexes'):upgrade(engine)
    assert 'schema_revisions' not in inspect(engine).get_table_names()


def test_historical_valuation_cannot_use_current_yahoo_snapshot():
    from backend.models import FinancialCache
    from backend.financial_data import digest
    database=create_engine('sqlite://');Base.metadata.create_all(database)
    company,filings,rows=fixture()
    with database.begin() as c:
        persist(c,company,filings,rows)
        c.execute(FinancialCache.__table__.insert().values(key=digest(['yahoo-current','DEMO']),expires_at=NOW.timestamp()+1000,
            payload={'currency':'USD','regularMarketPrice':100,'sharesOutstanding':10000000,'regularMarketTime':NOW.timestamp(),'provider':'yahoo','retrieved_at':NOW.isoformat()}))
    assert report(database,'DEMO',now=NOW)['metrics']['market_cap']['value']==1000000000
    assert report(database,'DEMO',now=NOW-timedelta(seconds=1))['market_snapshot'] is None
    assert report(database,'DEMO',now=NOW+timedelta(seconds=1000))['market_snapshot'] is None
    historical=report(database,'DEMO',cutoff=NOW,now=NOW)
    assert historical['metrics']['market_cap']['value'] is None and historical['market_snapshot'] is None


def test_share_count_change_is_not_labeled_dilution():
    _,_,rows=fixture()
    result=calculate(rows,period='annual',cutoff=NOW)
    assert 'share_dilution_yoy' not in result['metrics']
    assert 'NOT a dilution estimate' in result['metrics']['share_count_change_yoy']['definition']


def test_realistic_separate_filings_do_not_invent_standalone_cash_flow():
    import json
    from pathlib import Path
    data=json.loads((Path(__file__).parent/'fixtures/financial_sec_realistic.json').read_text())
    _,_,rows=normalize('TEST','0000000001',data['companyfacts'],data['submissions'],NOW)
    quarters=period_rows(rows,NOW,'quarterly')
    assert len([r for r in quarters if r['concept']=='revenue'])==3
    # A later filing does not necessarily restate the earlier cumulative amount.
    # Without a common filing/reconciliation, Q2/Q3/Q4 cash flow is withheld.
    cf=[r for r in quarters if r['concept']=='operating_cash_flow']
    assert len(cf)==1 and cf[0]['end']==date(2024,12,31)
    annual=calculate(rows,period='annual',cutoff=NOW)
    assert annual['metrics']['free_cash_flow']['value']==107


def test_normalization_preserves_supported_decimal_precision():
    facts,sub=sec_fixture()
    entry=facts['facts']['us-gaap']['RevenueFromContractWithCustomerExcludingAssessedTax']['units']['USD'][0]
    entry['val']='12345678901234567890123.12345678'
    rows=normalize('TEST','0000000001',facts,sub,NOW)[2]
    assert next(r for r in rows if r['concept']=='revenue' and r['end']==date(2024,12,31))['value']==Decimal(entry['val'])
    entry['val']='1.000000001'
    rows=normalize('TEST','0000000001',facts,sub,NOW)[2]
    assert not any(r['concept']=='revenue' and r['end']==date(2024,12,31) for r in rows)


def test_refresh_cli_reports_failures_for_scheduler(monkeypatch,capsys):
    from scripts import refresh_fundamentals as cli
    monkeypatch.setattr(cli,'require_current',lambda _:None)
    monkeypatch.setattr(cli,'names',lambda _:{'AAPL':'Apple'})
    monkeypatch.setattr(cli,'refresh_company',lambda *a:{'status':'provider_error'})
    import sys
    monkeypatch.setattr(sys,'argv',['refresh_fundamentals'])
    assert cli.main()==1
    assert 'provider_error' in capsys.readouterr().out
    monkeypatch.setattr(cli,'refresh_company',lambda *a:{'status':'ok','cache_hit':True})
    assert cli.main()==0


def test_nonoperating_interest_line_is_distinct_and_never_added_twice():
    facts, sub = sec_fixture()
    tags = facts['facts']['us-gaap']
    annual = tags['NetCashProvidedByUsedInOperatingActivities']['units']['USD'][-1]
    def amount(value):
        return {'units': {'USD': [dict(annual, val=value)]}}
    def coverage(financial=False):
        _, _, rows = normalize('TEST', '0000000001', facts, sub, NOW)
        return calculate(rows, period='annual', cutoff=NOW, financial_industry=financial)['metrics']['interest_coverage']
    tags.update(OperatingIncomeLoss=amount(300), InterestPaid=amount(2), FinanceLeaseInterestExpense=amount(4))
    assert coverage()['value'] is None
    tags['InterestExpenseNonoperating'] = amount(10)
    assert coverage()['value'] == 30
    assert coverage()['input_periods'][1]['tag'] == 'InterestExpenseNonoperating'
    assert coverage(True)['value'] is None
    tags['InterestExpense'] = amount(15)
    assert coverage()['value'] == 20


def test_ordinary_metered_sec_batch(monkeypatch):
    from backend.refresh_accounting import Meter, usage
    from backend.financial_ingestion import SecFetch
    import httpx
    engine=create_engine('sqlite://')
    Base.metadata.create_all(engine)
    monkeypatch.setenv('DATA_MODE','stored')
    monkeypatch.setenv('SEC_USER_AGENT','Market Observatory contact@example.test')
    facts, sub=sec_fixture()
    calls=[]
    def send(req):
        calls.append(req.url.path)
        return httpx.Response(200,json=({'0':{'ticker':'TEST','cik_str':1}} if 'company_tickers' in req.url.path
            else facts if 'companyfacts' in req.url.path else sub))
    meter=Meter(engine,mock=httpx.MockTransport(send),clock=lambda:NOW)
    for hit in (False,True):
        result=refresh_company(engine,'TEST',now=NOW,fetch=SecFetch(meter,'statements'),sleep=lambda _:None)
        assert result['status']=='ok' and result['cache_hit']==hit
    with engine.connect() as c:
        assert usage(c,NOW)['sec']['daily']['http']==len(calls)==3
        assert usage(c,NOW)['sec']['daily']['hits']==1
        assert len(c.execute(select(FinancialObservation.id)).all())==12
