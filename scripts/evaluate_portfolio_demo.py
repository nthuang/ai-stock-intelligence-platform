"""Separate reproducible fictional ledger/performance artifact, never a backtest."""
import os
os.environ['PYTHON_DOTENV_DISABLED']='1'
import argparse,json
from datetime import datetime,timezone
from pathlib import Path
from backend.portfolio_demo import snapshot


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True);args=parser.parse_args()
    path=Path(args.output)
    if path.name in ('backtest_metrics.json','news_evaluation.json'):parser.error('Refusing protected artifact name')
    report={'purpose':'Fictional personal-ledger reconstruction, not live holdings, a strategy backtest or predictive evidence.',
        'snapshot':snapshot(datetime(2026,6,30,23,59,tzinfo=timezone.utc))}
    # Platform expm1 implementations can differ by one ULP. Round only the exported XIRR.
    xirr = report['snapshot']['performance']['money_weighted_return']
    if xirr['value_pct'] is not None:
        xirr['value_pct'] = round(xirr['value_pct'], 12)
    path.write_text(json.dumps(report, indent=2, sort_keys=True, default=str, allow_nan=False) + '\n',
                    encoding='utf-8', newline='\n')
    print('Wrote separate fictional portfolio accounting artifact to '+str(path))


if __name__=='__main__':main()
