"""Reproducible descriptive fictional screening artifact; no backtest or providers."""
import os
os.environ['PYTHON_DOTENV_DISABLED']='1'
os.environ['DATA_MODE']='demo'
import argparse
from datetime import datetime,timezone,timedelta
import json
from pathlib import Path
from sqlalchemy import create_engine
from backend.financial_demo import seed
from backend.models import Base,FinancialRefresh
from backend.screening import ScreenRequest,search
from backend.technical import report


def evaluate():
    database=create_engine('sqlite://');Base.metadata.create_all(database);seed(database)
    now=datetime(2026,7,1,tzinfo=timezone.utc)
    with database.begin() as connection:connection.execute(FinancialRefresh.__table__.update().values(
        last_success=now,last_attempt=now,next_attempt=now+timedelta(days=1)))
    spec=ScreenRequest(universe='demo',columns=['fundamental.revenue_growth_yoy','technical.rsi_14','risk.beta'],
        groups=[{'conditions':[{'metric':'fundamental.revenue_growth_yoy','op':'gt','value':0},
                              {'metric':'technical.rsi_14','op':'between','value':0,'upper':100}]}])
    results=[]
    for cutoff in ('2024-01-03T15:00:00+00:00','2025-06-30T23:59:00+00:00','2026-06-30T23:59:00+00:00'):
        result=search(database,spec.model_copy(update={'cutoff':datetime.fromisoformat(cutoff)}),now=now)
        rows=result['rows']+result['excluded']
        results.append({'cutoff':cutoff,'snapshot_id':result['snapshot_id'],'matches':result['total_matches'],
            'observations':[{k:v for k,v in row.items() if k!='warnings'} for row in rows]})
    structure=report(database,'DEMO',synthetic=True,cutoff=now,now=now)['analysis']
    database.dispose()
    return {'purpose':'Fictional descriptive screen replay; not returns, strategy optimization or point-in-time membership validation.',
        'universe':'One fictional DEMO company and fictional DEMO_BENCH benchmark; unchanged financial fixture.',
        'methodology_version':'deterministic-screen-v1','request':spec.model_dump(mode='json'),
        'snapshots':results,'structure_summary':{'pivots':len(structure['pivots']),
            'confirmed_patterns':[p for p in structure['patterns'] if p['status']=='confirmed']}}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True);args=parser.parse_args()
    output=Path(args.output)
    if output.name in ('backtest_metrics.json','filing_relevance_judgments.jsonl'):parser.error('Refusing protected artifact name')
    output.write_text(json.dumps(evaluate(),indent=2,sort_keys=True,default=str,allow_nan=False)+'\n',encoding='utf-8')
    print('Wrote fictional descriptive screening evaluation to '+str(output))


if __name__=='__main__':main()
