"""Deterministic synthetic statements for fictional DEMO Learning Company only."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from backend.financial_data import CONCEPTS, digest
from backend.financial_ingestion import persist, upsert
from backend.models import FinancialRefresh


def fixture():
    retrieved = datetime(2026, 2, 15, tzinfo=timezone.utc)
    company = dict(ticker='DEMO', cik='0000000000', name='DEMO Learning Company — SYNTHETIC',
                   sic='3571', provider='synthetic', retrieved_at=retrieved, synthetic=True)
    rows = []
    for year in range(2021, 2026):
        for quarter, (month, day) in enumerate(((3,31),(6,30),(9,30),(12,31)),1):
            end=date(year,month,day)
            start=date(year,month-2,1)
            scale=Decimal(year-2020)
            revenue=Decimal(100_000_000)*scale+Decimal(quarter*1_000_000)
            values={'revenue':revenue,'gross_profit':revenue*Decimal('.6'),'operating_income':revenue*Decimal('.25'),
                    'net_income':revenue*Decimal('.2'),'eps_diluted':revenue*Decimal('.2')/10_000_000,
                    'operating_cash_flow':revenue*Decimal('.3'),'capex':revenue*Decimal('.1'),
                    'depreciation_amortization':revenue*Decimal('.03'),'interest_expense':Decimal(1_000_000),
                    'cash':Decimal(50_000_000)*scale,'assets':Decimal(500_000_000)*scale,
                    'equity':Decimal(300_000_000)*scale,'current_assets':Decimal(150_000_000)*scale,
                    'current_liabilities':Decimal(75_000_000)*scale,'current_debt':Decimal(10_000_000)*scale,
                    'long_term_debt':Decimal(30_000_000)*scale,'shares_outstanding':Decimal(10_000_000)}
            for concept,value in values.items():
                kind,tags=CONCEPTS[concept]
                available=datetime.combine(end+timedelta(days=30),datetime.min.time(),timezone.utc)
                row=dict(ticker='DEMO',provider='synthetic',concept=concept,taxonomy='synthetic',tag=tags[0],
                    unit='shares' if concept=='shares_outstanding' else 'USD/shares' if kind=='per_share' else 'USD',
                    value=value,start=None if kind=='instant' else start,end=end,
                    period_kind='instant' if kind=='instant' else 'quarter',fiscal_year=year,fiscal_period=f'Q{quarter}',
                    accession=f'SYNTHETIC-{year}-Q{quarter}',form='10-Q',filed=available.date(),available_at=available,
                    accepted_at=available,retrieved_at=retrieved,source_url='',synthetic=True)
                rows.append({'id':digest([concept,start,end,'quarter']),**row})
        for concept,(kind,_) in CONCEPTS.items():
            flows=[r for r in rows if r['concept']==concept and r['fiscal_year']==year and r['period_kind']=='quarter']
            if len(flows)!=4 or kind=='instant':
                continue
            annual={**flows[-1], 'start':date(year,1,1),'value':sum(r['value'] for r in flows),
                    'period_kind':'annual','fiscal_period':'FY','form':'10-K','accession':f'SYNTHETIC-{year}-FY'}
            annual['id']=digest([concept,year,'annual'])
            rows.append(annual)
    return company, [], rows


def seed(engine):
    import os
    if os.getenv('DATA_MODE') != 'demo':
        raise RuntimeError('Synthetic financial seeding requires DATA_MODE=demo')
    company, filings, rows=fixture()
    now=datetime.now(timezone.utc)
    with engine.begin() as connection:
        persist(connection,company,filings,rows)
        upsert(connection,FinancialRefresh.__table__,[dict(ticker='DEMO',last_success=now,last_attempt=now,
               next_attempt=now+timedelta(days=1),status='ok',error=None)],['ticker'])
