"""SEC facts normalization and conservative fiscal-period reconstruction.

Pure functions: no network, database, frontend, or AI dependencies.
"""
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation, Context
from hashlib import sha256
import json
import re
from zoneinfo import ZoneInfo

# Alternatives are limited to consolidated concepts with the documented meaning.
# Do not substitute gross revenue, restricted cash, total liabilities, or equity
# including noncontrolling interests for the narrower concepts used here.
CONCEPTS = {
    'revenue': ('flow', ('RevenueFromContractWithCustomerExcludingAssessedTax', 'Revenues', 'SalesRevenueNet')),
    'gross_profit': ('flow', ('GrossProfit',)),
    'operating_income': ('flow', ('OperatingIncomeLoss',)),
    'net_income': ('flow', ('NetIncomeLoss',)),
    'eps_diluted': ('per_share', ('EarningsPerShareDiluted',)),
    'operating_cash_flow': ('flow', ('NetCashProvidedByUsedInOperatingActivities',)),
    'capex': ('flow', ('PaymentsToAcquirePropertyPlantAndEquipment',)),
    'depreciation_amortization': ('flow', ('DepreciationDepletionAndAmortization',)),
    'interest_expense': ('flow', ('InterestExpense',)),
    'nonoperating_interest_expense': ('flow', ('InterestExpenseNonoperating',)),
    'dividends_paid': ('flow', ('PaymentsOfDividendsCommonStock',)),
    'cash': ('instant', ('CashAndCashEquivalentsAtCarryingValue',)),
    'assets': ('instant', ('Assets',)),
    'liabilities': ('instant', ('Liabilities',)),
    'equity': ('instant', ('StockholdersEquity',)),
    'current_assets': ('instant', ('AssetsCurrent',)),
    'current_liabilities': ('instant', ('LiabilitiesCurrent',)),
    'current_debt': ('instant', ('DebtCurrent',)),
    'long_term_debt': ('instant', ('LongTermDebtNoncurrent',)),
    'shares_outstanding': ('instant', ('CommonStockSharesOutstanding', 'EntityCommonStockSharesOutstanding')),
}
TAG_MAP = {tag: (concept, kind) for concept, (kind, tags) in CONCEPTS.items() for tag in tags}
FORMS = {'10-K', '10-K/A', '10-Q', '10-Q/A'}
UTC = timezone.utc


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def utc(value):
    parsed = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)


def filing_time(filed, accepted=None):
    """Explicit offsets honored; offsetless SEC acceptance uses New York time.

    Missing exact times become available at next New York midnight, never at
    the start of the filing day. This is conservative, not a dissemination log.
    """
    if accepted:
        parsed = datetime.fromisoformat(str(accepted).replace('Z', '+00:00'))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=ZoneInfo('America/New_York'))
        return parsed.astimezone(UTC)
    return datetime.combine(filed + timedelta(days=1), time.min, ZoneInfo('America/New_York')).astimezone(UTC)


def cik_for(ticker, mapping):
    for row in mapping.values():
        if isinstance(row, dict) and str(row.get('ticker', '')).upper() == ticker.upper():
            cik = str(row.get('cik_str', ''))
            if cik.isdigit() and 0 < int(cik) < 10**10:
                return cik.zfill(10)
    return None


def normalize(ticker, cik, facts, submissions, retrieved_at):
    if str(facts.get('cik', '')).zfill(10) != cik or str(submissions.get('cik', '')).zfill(10) != cik:
        raise ValueError('Provider CIK mismatch')
    recent = submissions.get('filings', {}).get('recent', {})
    filings = {}
    for i, accession in enumerate(recent.get('accessionNumber', [])):
        def item(key):
            values = recent.get(key, [])
            return values[i] if i < len(values) else None
        if item('form') not in FORMS or not re.fullmatch(r'\d{10}-\d{2}-\d{6}', str(accession)):
            continue
        filed = date.fromisoformat(item('filingDate'))
        acceptance = item('acceptanceDateTime')
        filings[accession] = dict(id=digest([ticker, accession]), ticker=ticker, accession=accession,
            form=item('form'), filed=filed, accepted_at=filing_time(filed, acceptance) if acceptance else None,
            report_date=date.fromisoformat(item('reportDate')) if item('reportDate') else None,
            source_url=f'https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace("-", "")}/{accession}-index.html',
            retrieved_at=retrieved_at)
    observations = {}
    for taxonomy in ('us-gaap', 'dei'):
        for tag, detail in facts.get('facts', {}).get(taxonomy, {}).items():
            if tag not in TAG_MAP or (taxonomy == 'dei' and tag != 'EntityCommonStockSharesOutstanding'):
                continue
            concept, kind = TAG_MAP[tag]
            for unit, entries in detail.get('units', {}).items():
                if not (re.fullmatch(r'[A-Z]{3}', unit) or unit == 'shares' or re.fullmatch(r'[A-Z]{3}/shares', unit)):
                    continue
                if (concept == 'shares_outstanding') != (unit == 'shares') or (kind == 'per_share') != ('/shares' in unit):
                    continue
                for entry in entries:
                    if entry.get('form') not in FORMS:
                        continue
                    try:
                        accession = entry['accn']
                        if not re.fullmatch(r'\d{10}-\d{2}-\d{6}', accession):
                            continue
                        end, filed = date.fromisoformat(entry['end']), date.fromisoformat(entry['filed'])
                        start = date.fromisoformat(entry['start']) if entry.get('start') else None
                        value = Decimal(str(entry['val'])).normalize(Context(prec=40))
                        if not value.is_finite() or abs(value) >= Decimal('1e24') or value.as_tuple().exponent < -8 or end > filed:
                            continue
                        if kind == 'instant' and start is not None or kind != 'instant' and start is None:
                            continue
                        days = (end-start).days+1 if start else 0
                        if start and not 1 <= days <= 380:
                            continue
                        period_kind = 'instant' if not start else 'quarter' if 70 <= days <= 105 else 'annual' if 350 <= days <= 380 else 'ytd' if 150 <= days <= 300 else 'other'
                        filing = filings.get(accession)
                        accepted = filing['accepted_at'] if filing else None
                        available = filing_time(filed, accepted.isoformat() if accepted else None)
                        # Reject impossible/mismatched filing metadata instead of moving facts earlier.
                        if accepted and (filing['filed'] != filed or accepted.date() < filed - timedelta(days=1)):
                            available, accepted = filing_time(filed), None
                        source_url = f'https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace("-", "")}/{accession}-index.html'
                        record = dict(ticker=ticker, provider='sec', taxonomy=taxonomy, tag=tag,
                            concept=concept, unit=unit, value=value, start=start, end=end, period_kind=period_kind,
                            fiscal_year=entry.get('fy'), fiscal_period=entry.get('fp'), accession=accession,
                            form=entry['form'], filed=filed, accepted_at=accepted, available_at=available,
                            retrieved_at=retrieved_at, source_url=source_url, synthetic=False)
                        key = digest([ticker, taxonomy, tag, unit, start, end, accession, value])
                        observations[key] = {'id': key, **record}
                        # Older submissions not in the recent window still get filing provenance.
                        if accession not in filings:
                            filings[accession] = dict(id=digest([ticker, accession]), ticker=ticker, accession=accession,
                                form=entry['form'], filed=filed, accepted_at=None, report_date=None,
                                source_url=source_url, retrieved_at=retrieved_at)
                    except (ValueError, TypeError, KeyError, InvalidOperation):
                        continue
    company = dict(ticker=ticker, cik=cik, name=str(submissions.get('name') or facts.get('entityName') or ticker)[:240],
                   sic=str(submissions.get('sic') or '')[:8] or None, provider='sec', retrieved_at=retrieved_at, synthetic=False)
    return company, list(filings.values()), list(observations.values())


def select_versions(observations, cutoff, unit='USD'):
    """Resolve versions before tag alternatives. Conflicting facts are unavailable."""
    groups = {}
    for raw in observations:
        row = dict(raw)
        if utc(row['available_at']) > cutoff or row['end'] > cutoff.date() or row['unit'] not in (unit, unit+'/shares', 'shares'):
            continue
        key = (row['concept'], row['tag'], row['unit'], row['start'], row['end'])
        groups.setdefault(key, []).append(row)
    candidates = {}
    for key, rows in groups.items():
        latest = max((utc(r['available_at']), r['accession']) for r in rows)
        newest = [r for r in rows if (utc(r['available_at']), r['accession']) == latest]
        if len({Decimal(str(r['value'])) for r in newest}) != 1:
            continue  # conflicting same-filing fact, never choose arbitrarily
        row = newest[0]
        canonical = (row['concept'], row['unit'], row['start'], row['end'])
        candidates.setdefault(canonical, []).append(row)
    result = []
    for rows in candidates.values():
        # Newer filing wins; mapped alternatives only break same-version ties.
        row = max(rows, key=lambda r: (utc(r['available_at']), r['accession'], -CONCEPTS[r['concept']][1].index(r['tag'])))
        result.append({**row, 'value': Decimal(str(row['value'])), 'observation_ids': [row['id']], 'derived': False})
    return result


def quarters(rows):
    """Compatible cumulative subtraction, never subtract EPS or weighted shares.

    Derivation requires same tag, unit, fiscal start and SAME filing accession:
    this deliberately declines incomplete or potentially restated combinations.
    """
    result = [r for r in rows if r['period_kind'] == 'quarter']
    direct = {(r['concept'], r['unit'], r['start'], r['end']) for r in result}
    for row in rows:
        if row['period_kind'] not in ('ytd', 'annual') or CONCEPTS[row['concept']][0] != 'flow':
            continue
        prior = [r for r in rows if r['concept'] == row['concept'] and r['tag'] == row['tag'] and
                 r['unit'] == row['unit'] and r['start'] == row['start'] and r['end'] < row['end'] and
                 r['accession'] == row['accession'] and 70 <= (row['end']-r['end']).days <= 105]
        if len(prior) != 1:
            continue
        earlier = prior[0]
        start = earlier['end'] + timedelta(days=1)
        if (row['concept'], row['unit'], start, row['end']) in direct:
            continue
        result.append({**row, 'start': start, 'value': row['value']-earlier['value'], 'period_kind': 'quarter',
                       'observation_ids': earlier['observation_ids']+row['observation_ids'], 'derived': True})
    return result


def reconciled_quarters(observations, selected, quarterly, cutoff, unit):
    """Trace an unamended SEC fiscal sequence, never splice restated comparatives."""
    from collections import defaultdict
    groups=defaultdict(lambda:defaultdict(list))
    versions=defaultdict(set)
    witnesses=defaultdict(dict)
    blocked=set()
    reported={(r['ticker'],r['concept'],r['tag'],r['start'],r['end']):r
              for r in quarterly if r['unit']==unit}
    for r in observations:
        if (r.get('provider')!='sec' or r.get('synthetic') or r['unit']!=unit
                or r['taxonomy']!='us-gaap' or not r['start'] or utc(r['available_at'])>cutoff
                or r['end']>cutoff.date() or CONCEPTS[r['concept']][0]!='flow'):
            continue
        key=(r['ticker'],r['concept'],r['tag'])
        versions[key+(r['start'],r['end'])].add(Decimal(str(r['value'])))
        if r.get('accepted_at') and utc(r['accepted_at'])<=cutoff and r['form']=='10-Q':
            witnesses[key+(r['start'],r['end'])][r['accession']]=r
        fp=r.get('fiscal_period')
        if fp not in ('Q1','Q2','Q3','FY') or not r.get('fiscal_year'):
            continue
        n=('Q1','Q2','Q3','FY').index(fp)+1
        if (r['period_kind']!=('quarter','ytd','ytd','annual')[n-1]
                or not 70*n <= (r['end']-r['start']).days+1 <= 105*n):
            continue
        groups[key+(r['fiscal_year'],r['start'])][n].append(r)
    active={(r['ticker'],r['concept'],r['tag'],r['start'],r['end']) for r in selected if r['unit']==unit}
    for (ticker,concept,tag,fy,start),periods in groups.items():
        # Require a confirming comparative in another accepted accession.
        # A single sequence of four filings alone cannot exclude recasts.
        anchors=[(ticker,concept,tag,start,r['end']) for group in periods.values() for r in group]
        confirmed=next((k for k in anchors if len(witnesses[k])>1 and len(versions[k])==1),None)
        prior=None
        for n in range(1,5):
            if len(periods[n])!=1:break
            row=periods[n][0]
            key=(ticker,concept,tag,start,row['end'])
            if (key not in active or len(versions[key])!=1 or not row.get('accepted_at')
                    or utc(row['accepted_at'])>cutoff or row['form']!=('10-K' if n==4 else '10-Q')
                    or not 0<=(row['filed']-row['end']).days<=100):
                break
            if prior:
                if (prior['accession']==row['accession'] or utc(prior['available_at'])>=utc(row['available_at'])
                        or not 70<=(row['end']-prior['end']).days<=105):
                    break
                q_start=prior['end']+timedelta(days=1)
                q_key=(ticker,concept,tag,q_start,row['end'])
                delta=Decimal(str(row['value']))-Decimal(str(prior['value']))
                if (versions[q_key] and versions[q_key]!={delta}) or (concept=='capex' and delta<0):
                    blocked.add(q_key)
                    break
                if q_key in reported:
                    if reported[q_key]['value']!=delta:break
                elif not versions[q_key]:
                    # For a new interim sequence, verify the same prior-year
                    # comparative in this accession against its original filing.
                    anchor=confirmed or next((k for k in witnesses if
                            k[:3]==(ticker,concept,tag) and len(witnesses[k])>1
                            and row['accession'] in witnesses[k] and len(versions[k])==1
                            and 350<=(start-k[3]).days<=380 and 350<=(row['end']-k[4]).days<=380
                            ),None)
                    if not anchor:break
                    proof=list(witnesses[anchor].values())
                    item={**row,'start':q_start,'value':delta,'period_kind':'quarter','derived':True,
                          'observation_ids':[prior['id'],row['id']],
                          'derived_from_accessions':[prior['accession'],row['accession']],
                          'reconciliation_ids':[r['id'] for r in proof],
                          'available_at':max(utc(r['available_at']) for r in [*proof,prior,row]),
                          'retrieved_at':max(utc(prior['retrieved_at']),utc(row['retrieved_at']))}
                    reported[q_key]=item
                    quarterly.append(item)
            prior=row
    return blocked


def period_rows(observations, cutoff, period, unit='USD'):
    selected = select_versions(observations, cutoff, unit)
    if period == 'annual':
        return [r for r in selected if r['period_kind'] in ('annual', 'instant')]
    quarterly = quarters(selected)
    blocked = reconciled_quarters(observations,selected,quarterly,cutoff,unit)
    if period == 'quarterly':
        return quarterly + [r for r in selected if r['period_kind'] == 'instant']
    if period != 'ttm':
        raise ValueError('Unknown financial period')
    totals = [dict(r, period_kind='ttm') for r in selected if r['period_kind'] == 'annual' and CONCEPTS[r['concept']][0] == 'flow']
    existing = {(r['concept'], r['unit'], r['end']) for r in totals}
    for last in quarterly:
        if CONCEPTS[last['concept']][0] != 'flow' or (last['concept'], last['unit'], last['end']) in existing:
            continue
        chain = [last]
        while len(chain) < 4:
            prior = [r for r in quarterly if r['concept'] == last['concept'] and r['unit'] == last['unit'] and
                     r['tag'] == last['tag'] and r['end'] == chain[0]['start']-timedelta(days=1)]
            if len(prior) != 1:
                break
            chain.insert(0, prior[0])
        if any((r['ticker'],r['concept'],r['tag'],r['start'],r['end']) in blocked for r in chain):
            continue
        if len(chain) == 4 and 350 <= (last['end']-chain[0]['start']).days+1 <= 380:
            totals.append({**last, 'start': chain[0]['start'], 'value': sum(r['value'] for r in chain), 'period_kind': 'ttm',
                           'observation_ids': list(dict.fromkeys(i for r in chain for i in r['observation_ids'])),
                           'reconciliation_ids':sorted({i for r in chain for i in r.get('reconciliation_ids',[])}),
                           'quarter_spans':[(r['start'],r['end']) for r in chain],
                           'available_at': max(utc(r['available_at']) for r in chain),
                           'retrieved_at': max(utc(r['retrieved_at']) for r in chain), 'derived': True})
    return totals + [r for r in selected if r['period_kind'] == 'instant']
