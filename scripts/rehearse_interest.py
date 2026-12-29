"""Offline Dec 28 interest rehearsal. Only a dedicated restore is writable."""
from collections import Counter
from datetime import timedelta
from decimal import Decimal
import json
import os
from pathlib import Path

from sqlalchemy import create_engine, select, text
from backend.financial_data import digest, normalize, select_versions
from backend.financial_ingestion import upsert
from backend.fundamentals import report
from backend.models import FinancialCache, FinancialCompany, FinancialObservation

TARGET='market_ready_interest_20261228'


def verify(ok):
    if not ok:
        raise RuntimeError('Unexpected rehearsal data or database')


def candidates(c):
    def cached(url):
        return c.scalar(select(FinancialCache.payload).where(FinancialCache.key==digest(url)))
    results=[]
    for issuer in c.execute(select(FinancialCompany.__table__)).mappings():
        ticker,cik=issuer['ticker'],issuer['cik']
        verify(ticker in ('AAPL','MSFT','NVDA') and not 6000<=int(issuer['sic'])<=6999)
        facts=cached(f'https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json')
        submissions=cached(f'https://data.sec.gov/submissions/CIK{cik}.json')
        _,_,rows=normalize(ticker,cik,facts,submissions,issuer['retrieved_at'])
        for r in rows:
            if r['concept']!='nonoperating_interest_expense':
                continue
            verify(r['taxonomy']=='us-gaap' and r['tag']=='InterestExpenseNonoperating'
                   and r['unit']=='USD' and r['value']>0 and r['accepted_at']
                   and r['available_at']>=r['accepted_at'] and r['start']<r['end']
                   and r['form'] in ('10-Q','10-K') and r['period_kind'] in ('quarter','ytd','annual'))
            entries=facts['facts']['us-gaap'][r['tag']]['units']['USD']
            verify(any(x['accn']==r['accession'] and x['start']==str(r['start']) and x['end']==str(r['end'])
                       and Decimal(str(x['val']))==r['value'] for x in entries))
            verify(not select_versions([r],r['available_at']-timedelta(microseconds=1))
                   and select_versions([r],r['available_at']))
            results.append(r)
    verify(Counter(r['ticker'] for r in results)=={'MSFT':28,'NVDA':34})
    return sorted(results,key=lambda r:r['id'])


def main():
    engine=create_engine(os.environ['DATABASE_URL'])
    verify(engine.url.database==TARGET and os.environ['DATA_MODE']=='stored')
    table=FinancialObservation.__table__
    with engine.begin() as c:
        verify(tuple(c.execute(text("select current_database(),current_setting('port'),inet_server_addr(),current_schema()")).one())
               ==(TARGET,'55491',None,'public'))
        def index():
            return {r['id']:digest(dict(r)) for r in c.execute(select(table)).mappings()}
        before=index()
        verify(len(before)==10102)
        rows=candidates(c)
        for _ in range(2):
            upsert(c,table,rows,['id'],update=False)
            after=index()
            verify(len(after)==10164 and before.items()<=after.items()
                   and after.keys()-before.keys()=={r['id'] for r in rows})
    for t in ('MSFT','NVDA'):
        report_data=report(engine,t,period='annual',limit=1)
        metric=report_data['metrics']['interest_coverage']
        source={r['concept']:r for r in report_data['sources'] if r['id'] in metric['observation_ids']}
        income=source['operating_income']
        cost=source['nonoperating_interest_expense']
        verify(income['accession']==cost['accession'] and income['start']==cost['start']
               and income['end']==cost['end'] and income['unit']==cost['unit']=='USD')
        verify(abs(income['value']/cost['value']-metric['value'])<1e-9)
        print(t,income['accession'],income['end'],metric['value'])
    path=Path(os.environ['ROOT'])/'interest-20261228.private.json'
    with path.open('x') as out:
        json.dump(rows,out,default=str,sort_keys=True,indent=2)
    print('Preserved 10102. First pass +62, second +0. IDs digest',digest([r['id'] for r in rows]))


if __name__=='__main__':
    main()
