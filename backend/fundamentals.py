"""Typed deterministic fundamental services, independent of prompts/providers/UI."""
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Literal
from sqlalchemy import select
from backend.financial_data import period_rows, select_versions, utc, digest, CONCEPTS
from backend.models import FinancialCompany, FinancialObservation, FinancialRefresh, FinancialCache

Period = Literal['annual', 'quarterly', 'ttm']
DEFINITIONS = {
    'market_cap': 'Current Yahoo price × current Yahoo shares outstanding, same retrieved snapshot; never historical.',
    'enterprise_value': 'Simplified EV = market cap + current debt + noncurrent long-term debt − cash. Excludes preferred equity and noncontrolling interests.',
    'trailing_pe': 'Current market cap / TTM net income attributable to the parent; requires positive income.',
    'ev_revenue': 'Simplified enterprise value / positive TTM revenue; same limitations as enterprise value.',
    'earnings_yield': '100 × TTM net income / current market capitalization; negative earnings remain negative.',
    'price_to_sales': 'Current market cap / positive TTM revenue.',
    'price_to_book': 'Current market cap / positive latest period-end stockholders equity.',
    'ev_ebitda': 'Simplified EV / positive (TTM operating income + TTM depreciation, depletion and amortization). Operating EBITDA proxy, not adjusted EBITDA.',
    'price_to_free_cash_flow': 'Current market cap / positive TTM (operating cash flow − capital expenditures).',
    'free_cash_flow_yield': '100 × TTM free cash flow / current market cap. Negative FCF yields remain negative.',
    'dividend_yield': 'Unavailable without a reliable dated per-share dividend rate and matching price.',
    'forward_pe': 'Unavailable: no validated dated forward earnings estimate.',
    'peg': 'Unavailable: no validated dated growth estimate or forward earnings convention.',
    'revenue': 'Reported consolidated revenue, preserving the mapped accounting tag and period.',
    'gross_profit': 'Reported gross profit; never imputed from non-equivalent expense lines.',
    'operating_income': 'Reported operating income or loss.',
    'net_income': 'Reported NetIncomeLoss; not a substitute for comprehensive income.',
    'eps_diluted': 'Direct reported diluted EPS. Never subtract cumulative EPS; no TTM EPS synthesized from changing share denominators.',
    'gross_margin': '100 × gross profit / positive revenue for the same period and currency.',
    'operating_margin': '100 × operating income / positive revenue for the same period and currency.',
    'net_margin': '100 × net income / positive revenue for the same period and currency.',
    'roe': '100 × period net income / positive average of equity at start−1 day and end; not annualized for quarters.',
    'roa': '100 × period net income / positive average of assets at start−1 day and end; not annualized for quarters.',
    'roic': 'Unavailable until operating tax allocation and invested-capital conventions can be established reliably.',
    'free_cash_flow': 'Operating cash flow − positive cash payments to acquire property, plant and equipment for the same period. Excludes acquisitions.',
    'cash': 'CashAndCashEquivalentsAtCarryingValue at the exact financial period end; excludes restricted cash.',
    'assets': 'Reported assets at the financial period end.',
    'liabilities': 'Reported total liabilities at the financial period end. This is distinct from debt.',
    'equity': 'StockholdersEquity excluding noncontrolling interests at the financial period end.',
    'total_debt': 'DebtCurrent + LongTermDebtNoncurrent at the same period end. No missing component is assumed zero; lease-only tags are not substituted.',
    'net_debt': 'Total debt − cash at the same financial period end; can be negative.',
    'debt_to_equity': 'Total debt / positive period-end stockholders equity.',
    'current_ratio': 'Positive current assets / positive current liabilities at the same period end.',
    'interest_coverage': 'Operating income / positive interest expense for the same period.',
    'shares_outstanding': 'Reported instant common shares outstanding at the selected statement end; not weighted diluted shares.',
    'share_count_change_yoy': '100 × (period-end common shares / comparable prior-year common shares − 1). Unadjusted share-count change, NOT a dilution estimate; stock splits and issuance are not separated.',
    'revenue_growth_yoy': '100 × (revenue / positive prior-year comparable-period revenue − 1).',
    'net_income_growth_yoy': '100 × (net income / positive prior-year comparable-period net income − 1). Undefined for a nonpositive base.',
    'eps_growth_yoy': '100 × (direct EPS / positive prior-year direct EPS − 1). Corporate-action restatements may affect comparability.',
    'free_cash_flow_growth_yoy': '100 × (FCF / positive prior-year comparable-period FCF − 1).',
    'revenue_cagr': '(latest annual revenue / earlier positive annual revenue)^(1/fiscal-year intervals) − 1, ×100; requires contiguous annual periods, at most 5 intervals.',
}


@dataclass(frozen=True)
class Metric:
    value: float | None
    unit: str
    status: str
    reason: str | None
    definition: str
    observation_ids: list[str]


def calculate(observations: list[dict], *, period: Period = 'ttm', cutoff: datetime,
              currency: str = 'USD', period_end: date | None = None,
              market: dict | None = None, financial_industry: bool = False) -> dict:
    rows = period_rows(observations, cutoff, period, currency)
    flows = [r for r in rows if r['start']]
    ends = sorted({r['end'] for r in flows})
    end = period_end or (ends[-1] if ends else None)
    span = next((r for r in sorted(flows, key=lambda r: (r['end'], r['start']), reverse=True) if r['end'] == end), None)
    start = span['start'] if span else None
    chosen = {r['concept']: r for r in rows if r['end'] == end and (r['start'] is None or r['start'] == start)}
    metrics = {}

    def put(key, value=None, inputs=(), unit=currency, reason=None):
        inputs = [r for r in inputs if r]
        ids = sorted({i for r in inputs if r for i in r['observation_ids']})
        metrics[key] = asdict(Metric(float(value) if value is not None and value.is_finite() else None,
            unit, 'ok' if value is not None and value.is_finite() else 'unavailable',
            reason if value is None else None, DEFINITIONS.get(key, 'Reported financial observation.'), ids))
        metrics[key]['reconciliation_ids'] = sorted({i for r in inputs for i in r.get('reconciliation_ids',[])})
        metrics[key]['input_periods'] = [dict(concept=r['concept'], start=r['start'], end=r['end'], unit=r['unit'], tag=r['tag'], observation_ids=r['observation_ids']) for r in inputs]

    def value(key):
        return chosen[key]['value'] if key in chosen else None

    def ratio(key, numerator, denominator, inputs, percent=False):
        valid = numerator is not None and denominator is not None and denominator > 0
        put(key, numerator / denominator * (100 if percent else 1) if valid else None, inputs,
            '%' if percent else 'ratio', None if valid else 'Missing compatible inputs or nonpositive denominator')

    for key in ('revenue', 'gross_profit', 'operating_income', 'net_income', 'operating_cash_flow', 'capex', 'eps_diluted', 'cash', 'assets', 'liabilities', 'equity', 'shares_outstanding'):
        put(key, value(key), [chosen.get(key)], 'shares' if key == 'shares_outstanding' else currency+'/share' if key == 'eps_diluted' else currency,
            'No compatible reported observation for the selected period')
    fcf = value('operating_cash_flow')-value('capex') if value('operating_cash_flow') is not None and value('capex') is not None and value('capex') >= 0 else None
    fcf_inputs = [chosen.get('operating_cash_flow'), chosen.get('capex')]
    put('free_cash_flow', fcf, fcf_inputs, reason='Missing compatible operating cash flow or nonnegative capital expenditures')
    debt = value('current_debt')+value('long_term_debt') if all(value(k) is not None and value(k) >= 0 for k in ('current_debt', 'long_term_debt')) else None
    debt_inputs = [chosen.get('current_debt'), chosen.get('long_term_debt')]
    put('total_debt', debt, debt_inputs, reason='Both compatible debt components are required')
    net_debt = debt-value('cash') if debt is not None and value('cash') is not None else None
    put('net_debt', net_debt, debt_inputs+[chosen.get('cash')], reason='Missing debt or cash')
    for key, numerator in [('gross_margin','gross_profit'), ('operating_margin','operating_income'), ('net_margin','net_income')]:
        ratio(key, value(numerator), value('revenue'), [chosen.get(numerator), chosen.get('revenue')], True)
    ratio('debt_to_equity', debt, value('equity'), debt_inputs+[chosen.get('equity')])
    ratio('current_ratio', value('current_assets') if value('current_assets') is not None and value('current_assets') >= 0 else None, value('current_liabilities'), [chosen.get('current_assets'), chosen.get('current_liabilities')])
    # Keep the narrower nonoperating line distinct. Do not substitute paid
    # interest, a lease component or tax penalties for reported expense.
    interest = chosen.get('interest_expense')
    if interest is None and not financial_industry:
        interest = chosen.get('nonoperating_interest_expense')
    ratio('interest_coverage', value('operating_income'), interest['value'] if interest else None,
          [chosen.get('operating_income'), interest])
    if interest and interest['concept'] == 'nonoperating_interest_expense':
        metrics['interest_coverage']['definition'] = 'Operating income / positive reported nonoperating interest expense for the same period.'
    for key, balance in [('roe','equity'), ('roa','assets')]:
        prior = next((r for r in rows if r['concept'] == balance and start and r['end'] == start-timedelta(days=1)), None)
        average = (prior['value']+value(balance))/2 if prior and value(balance) is not None and prior['value'] > 0 and value(balance) > 0 else None
        ratio(key, value('net_income'), average, [chosen.get('net_income'), chosen.get(balance), prior], True)
    for key, concept in [('revenue_growth_yoy','revenue'), ('net_income_growth_yoy','net_income'), ('eps_growth_yoy','eps_diluted'), ('share_count_change_yoy','shares_outstanding')]:
        current = chosen.get(concept)
        prior = [r for r in rows if current and r['concept'] == concept and r['tag'] == current['tag'] and
                 350 <= (current['end']-r['end']).days <= 380 and
                 ((r['start'] is None and current['start'] is None) or
                  (r['start'] and current['start'] and abs((r['end']-r['start']).days-(current['end']-current['start']).days) <= 7))]
        earlier = prior[0] if len(prior) == 1 else None
        ratio(key, current['value']-earlier['value'] if current and earlier else None,
              earlier['value'] if earlier else None, [current, earlier], True)
    # FCF growth needs two complete, matching earlier cash-flow spans.
    past_cf = [r for r in rows if r['concept'] == 'operating_cash_flow' and end and start and r['start'] and
               350 <= (end-r['end']).days <= 380 and abs((end-start).days-(r['end']-r['start']).days) <= 7]
    prior_cf = past_cf[0] if len(past_cf) == 1 else None
    prior_capex = next((r for r in rows if prior_cf and r['concept'] == 'capex' and r['start'] == prior_cf['start'] and r['end'] == prior_cf['end'] and r['value'] >= 0), None)
    prior_fcf = prior_cf['value']-prior_capex['value'] if prior_cf and prior_capex else None
    ratio('free_cash_flow_growth_yoy', fcf-prior_fcf if fcf is not None and prior_fcf is not None else None, prior_fcf, fcf_inputs+[prior_cf, prior_capex], True)
    annual = [r for r in period_rows(observations, cutoff, 'annual', currency) if r['concept'] == 'revenue' and end and r['end'] <= end]
    annual.sort(key=lambda r:r['end'])
    chain = annual[-6:]
    valid_chain = len(chain) >= 2 and all(b['start'] == a['end']+timedelta(days=1) and b['tag'] == a['tag'] for a,b in zip(chain,chain[1:])) and chain[0]['value'] > 0 and chain[-1]['value'] > 0
    cagr = Decimal(str(((float(chain[-1]['value']/chain[0]['value']))**(1/(len(chain)-1))-1)*100)) if valid_chain else None
    put('revenue_cagr', cagr, chain if valid_chain else [], '%', 'At least two contiguous comparable positive annual revenues required')
    # Valuation uses TTM regardless of the statement selector, at its exact end.
    ttm = {r['concept']: r for r in period_rows(observations, cutoff, 'ttm', currency) if r['end'] == end and r['start']}
    if ttm:
        ttm_start = max(r['start'] for r in ttm.values())
        ttm = {k:r for k,r in ttm.items() if r['start'] == ttm_start}
    market_cap = None
    if market and market.get('currency') == currency and end and (cutoff.date()-end).days <= 550:
        try:
            price = Decimal(str(market.get('regularMarketPrice') or market.get('currentPrice')))
            shares = Decimal(str(market.get('sharesOutstanding')))
            quote = datetime.fromtimestamp(float(market['regularMarketTime']), timezone.utc)
            if price.is_finite() and shares.is_finite() and price > 0 and shares > 0 and timedelta(0) <= cutoff-quote <= timedelta(days=7):
                market_cap = price*shares
        except (ValueError, TypeError, ArithmeticError, KeyError):
            pass
    put('market_cap', market_cap, reason='Current, dated, same-currency Yahoo price/share snapshot required; historical valuation disabled')
    ev = market_cap+net_debt if market_cap is not None and net_debt is not None else None
    put('enterprise_value', ev, debt_inputs+[chosen.get('cash')], reason='Missing market cap or complete debt/cash data')
    def tv(key):
        return ttm[key]['value'] if key in ttm else None
    ttm_fcf = tv('operating_cash_flow')-tv('capex') if tv('operating_cash_flow') is not None and tv('capex') is not None and tv('capex') >= 0 else None
    ebitda = tv('operating_income')+tv('depreciation_amortization') if tv('operating_income') is not None and tv('depreciation_amortization') is not None else None
    for key, numerator, denominator, inputs in [
        ('trailing_pe',market_cap,tv('net_income'),[ttm.get('net_income')]),
        ('price_to_sales',market_cap,tv('revenue'),[ttm.get('revenue')]),
        ('ev_revenue',ev,tv('revenue'),[ttm.get('revenue'),*debt_inputs,chosen.get('cash')]),
        ('price_to_book',market_cap,value('equity'),[chosen.get('equity')]),
        ('ev_ebitda',ev,ebitda,[ttm.get('operating_income'),ttm.get('depreciation_amortization'),*debt_inputs,chosen.get('cash')]),
        ('price_to_free_cash_flow',market_cap,ttm_fcf,[ttm.get('operating_cash_flow'),ttm.get('capex')])]:
        ratio(key, numerator, denominator, inputs)
    ratio('earnings_yield',tv('net_income'),market_cap,[ttm.get('net_income')],True)
    ratio('free_cash_flow_yield',ttm_fcf,market_cap,[ttm.get('operating_cash_flow'),ttm.get('capex')],True)
    for key in ('forward_pe','peg','roic','dividend_yield'):
        put(key, reason=DEFINITIONS[key])
    if financial_industry:
        for key in ('enterprise_value','ev_ebitda','ev_revenue','debt_to_equity','current_ratio','interest_coverage'):
            metrics[key].update(value=None,status='not_applicable',reason='General industrial-company convention is unsuitable for financial-sector SIC 6000–6999')
    for key in ('market_cap','enterprise_value','trailing_pe','price_to_sales','price_to_book','ev_ebitda','price_to_free_cash_flow','free_cash_flow_yield','ev_revenue','earnings_yield'):
        metrics[key]['market_snapshot_id'] = digest(market) if market and metrics[key]['value'] is not None else None
    return {'period':period, 'period_start':start, 'period_end':end, 'currency':currency, 'metrics':metrics}


def report(engine, ticker: str, *, period: Period = 'ttm', cutoff: datetime | None = None,
           limit: int = 12, currency: str = 'USD', now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    boundary = cutoff or now
    if not 1 <= limit <= 40 or period not in ('annual','quarterly','ttm') or boundary.tzinfo is None or boundary > now:
        raise ValueError('Invalid financial query')
    if ticker in ('SPY','QQQ'):
        return {'ticker':ticker, 'status':'not_applicable', 'reason':'Equity accounting ratios do not apply to benchmark ETFs', 'metrics':{}, 'history':[], 'statements':[]}
    with engine.connect() as connection:
        company = connection.execute(select(FinancialCompany.__table__).where(FinancialCompany.ticker==ticker)).mappings().first()
        state = connection.execute(select(FinancialRefresh.__table__).where(FinancialRefresh.ticker==ticker)).mappings().first()
        rows = connection.execute(select(FinancialObservation.__table__).where(FinancialObservation.ticker==ticker,
            FinancialObservation.available_at<=boundary, FinancialObservation.end<=boundary.date())
            .order_by(FinancialObservation.end.desc(),FinancialObservation.id).limit(100001)).mappings().all()
        snapshot = connection.execute(select(FinancialCache.__table__).where(FinancialCache.key==digest(['yahoo-current',ticker]))).mappings().first()
    if len(rows)>100000:
        return {'ticker':ticker,'status':'unavailable','reason':'Observation query limit exceeded','metrics':{},'history':[],'statements':[]}
    if not company or not rows:
        return {'ticker':ticker,'status':'unsupported' if state and state['status']=='unsupported' else 'unavailable',
                'reason':state['error'] if state and state['error'] else 'No supported financial observations available by cutoff; run the explicit financial refresh job',
                'refresh':dict(state) if state else None,'metrics':{},'history':[],'statements':[]}
    observations = [dict(r) for r in rows]
    selected = period_rows(observations,boundary,period,currency)
    ends=sorted({r['end'] for r in selected if r['start']},reverse=True)[:limit]
    industry = bool(company['sic'] and company['sic'].isdigit() and 6000<=int(company['sic'])<=6999)
    from backend.market_calendar import quote_status
    status = quote_status(snapshot,now) if cutoff is None else {}
    market = snapshot['payload'] if status.get('eligible') else None
    kwargs=dict(period=period,cutoff=boundary,currency=currency,financial_industry=industry)
    latest=calculate(observations,market=market,**kwargs)
    # Identify the exact income span behind P/E even when a newer quarter exists.
    income_ids = latest['metrics']['trailing_pe']['observation_ids']
    income_rows = [r for r in observations if r['id'] in income_ids]
    basis = None
    if income_rows:
        kind = 'Reported fiscal year' if len(income_rows) == 1 and income_rows[0]['period_kind'] == 'annual' else 'TTM · four quarters'
        basis = f"{kind} ending {latest['period_end']}"
        if any(r['concept']=='net_income' and r['end'] > latest['period_end'] for r in observations if r['unit']==currency):
            basis += ' (newer interim earnings excluded)'
    latest['earnings_basis'] = basis
    # A display-only reconstruction at the original retrieval boundary. Never
    # pass these values into metrics, screens, historical queries or model tools.
    if cutoff is None:
        latest['quote_status'] = status
        if status.get('retrieved') and not market and not company['synthetic']:
            old = snapshot['payload']
            archived = calculate(observations,period='annual',cutoff=status['retrieved'],
                                 market=old,currency=currency,financial_industry=industry)
            m = archived['metrics']
            if m['market_cap']['value'] is not None:
                income = m['trailing_pe']['observation_ids']
                latest['last_known'] = dict(price=old.get('regularMarketPrice') or old.get('currentPrice'),
                    currency=currency,source=old.get('source') or 'Yahoo Finance',
                    shares=old.get('sharesOutstanding'), snapshot_id=digest(old),
                    period_end=archived['period_end'], period_start=archived['period_start'],
                    earnings_basis=('Fiscal year' if len(income)==1 else 'TTM · four quarters' if income else 'Unavailable'),
                    values={key:m[key]['value'] for key in ('market_cap','trailing_pe','price_to_sales',
                        'price_to_book','price_to_free_cash_flow','ev_revenue','ev_ebitda')})
    history=[calculate(observations,period_end=end,**kwargs) for end in reversed(ends)]
    # Supply full audit rows used by displayed metrics; no provider text as executable content.
    ids={i for item in [latest,*history] for metric in item['metrics'].values() for i in metric['observation_ids']}
    statements=[{**r,'value':float(r['value'])} for r in selected if r['end'] in ends]
    ids.update(i for row in statements for i in row['observation_ids'])
    ids.update(i for item in [latest,*history] for metric in item['metrics'].values() for i in metric['reconciliation_ids'])
    from backend.financial_ingestion import setting
    stale=not state or not state['last_success'] or now-utc(state['last_success'])>timedelta(hours=setting('FUNDAMENTALS_TTL_HOURS',24,1,168))
    return {'ticker':ticker,'status':'stale' if stale or (state and state['status']!='ok') else 'ok',
            'company':dict(company),'identity_note':'Current company identity is not a historical profile.',
            'synthetic':company['synthetic'],'analysis_cutoff':boundary,'retrieved_at':company['retrieved_at'],
            'refresh':dict(state) if state else None,'market_snapshot':market,'market_snapshot_id':digest(market) if market else None,'historical_valuation':'unavailable; current Yahoo snapshots are never treated as historical',
            **latest,'history':history,'statements':statements,
            'sources':[{**r,'value':float(r['value'])} for r in observations if r['id'] in ids],
            'limitations':([f'Earnings basis for valuation is {basis}.'] if market and basis else []) + ['SEC Company Facts contains standardized concepts, not complete rendered statements or footnotes.',
                'Missing or incompatible accounting inputs remain unavailable. Derived quarters use compatible same-filing facts or reconciled unamended SEC fiscal sequences. EPS is never subtracted.',
                'Current price history is reconstructed, not vintage point-in-time data. Historical valuation is deliberately unavailable.',
                'No single metric establishes investment quality. Financial institutions and industries require tailored accounting analysis.']}
