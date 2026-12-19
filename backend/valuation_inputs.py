"""Read-only valuation candidates; accounting observations never become hidden forecasts."""
from datetime import datetime, timezone
from backend import fundamentals
from backend.valuation import VERSION


CONCEPTS=('revenue','operating_income','operating_cash_flow','capex','depreciation_amortization',
          'interest_expense','current_assets','current_liabilities','cash','total_debt','shares_outstanding')


def prepare(engine,ticker,*,period='annual',cutoff=None,currency='USD'):
    report=fundamentals.report(engine,ticker,period=period,cutoff=cutoff,currency=currency)
    metrics=report.get('metrics',{});end=report.get('period_end');start=report.get('period_start')
    candidates={}
    for concept in CONCEPTS:
        metric=metrics.get(concept)
        rows=[r for r in report.get('statements',[]) if r['concept']==concept and r['end']==end and
              (r['start'] is None or r['start']==start)]
        row=rows[0] if len(rows)==1 else None
        if metric is not None:
            value=metric.get('value');ids=metric.get('observation_ids',[]);unit=metric.get('unit')
        else:
            value=float(row['value']) if row else None;ids=row['observation_ids'] if row else [];unit=row['unit'] if row else currency
        candidates[concept]={'value':value,'unit':unit,'period_start':start if row and row['start'] else None,
            'period_end':end,'observation_ids':ids,'classification':'derived_financial' if concept=='total_debt' or row and row.get('derived') else 'reported_financial',
            'input_periods':metric.get('input_periods',[]) if metric is not None else ([{k:row.get(k) for k in ('start','end','unit','tag','observation_ids')}] if row else []),
            'sources':[s for s in report.get('sources',[]) if s['id'] in ids],
            'reason':None if value is not None else 'No compatible observation for the selected reporting period'}
    for concept,reason in {
        'operating_tax_rate':'Operating tax allocation is not reliably mapped.',
        'change_noncash_working_capital':'Operating noncash working-capital changes cannot be inferred from total current balances.',
        'net_borrowing':'Debt issuance and repayment cash flows are not reliably mapped.',
        'annual_dividend_per_share':'Total dividends paid and instant shares do not establish a reliable annual per-share dividend.'}.items():
        candidates[concept]={'value':None,'reason':reason,'classification':'unavailable','observation_ids':[]}
    # Preserve the existing financial formula and lineage, with its actual accounting label.
    candidates['cfo_minus_capex']={**metrics.get('free_cash_flow',{'value':None,'reason':'Compatible CFO and capex unavailable'}),
                                  'classification':'derived_financial','period_start':start,'period_end':end,
                                  'sources':[s for s in report.get('sources',[]) if s['id'] in metrics.get('free_cash_flow',{}).get('observation_ids',[])]}
    for candidate in candidates.values():
        if candidate['value'] is None:
            candidate['classification']='unavailable'
    snapshot=report.get('market_snapshot');reference=None
    if snapshot and metrics.get('market_cap',{}).get('value') is not None:
        reference={'price':snapshot.get('regularMarketPrice') or snapshot.get('currentPrice'),
            'as_of':datetime.fromtimestamp(float(snapshot['regularMarketTime']),timezone.utc),
            'currency':currency,'classification':'market_observation','snapshot_id':report.get('market_snapshot_id')}
    return {'ticker':ticker,'status':'ok' if any(v.get('value') is not None for v in candidates.values()) else 'unavailable',
        'methodology_version':VERSION,'period':period,'period_start':start,'period_end':end,'currency':currency,
        'analysis_cutoff':report.get('analysis_cutoff',cutoff),'data_status':report.get('status'),
        'retrieved_at':report.get('retrieved_at'),'synthetic':report.get('synthetic',False),
        'candidates':candidates,'market_reference':reference,'fcff':None,'fcfe':None,
        'required_assumptions':['FCFF or FCFE starting annual cash flow with reviewed classification','growth path',
            'WACC for FCFF or cost of equity for FCFE','terminal growth','valuation-date share count',
            'FCFF: cash/nonoperating assets/debt/other claims bridge'],
        'warnings':['CFO minus capex is not automatically FCFF or FCFE. No missing tax, financing or working-capital input is assumed zero.',
            'Quarterly cash flows are not annualized; DCF requires an explicit annual base.',
            'Period-end shares may differ from valuation-date diluted shares; stock splits and dilution require review.',
            'Cash is not necessarily excess nonoperating cash. Debt book values may differ from market values.',
            'Historical current-market snapshots are withheld; client-entered reference prices remain assumptions.']}
