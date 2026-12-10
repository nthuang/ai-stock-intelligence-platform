"""Eligible evidence and predicate-checked interpretations; no free-form model claims."""
import math
from backend.agents.state import Evidence, Finding
from backend.news_cache import digest
from backend.evidence import interpret_evidence, TOPICS
from backend import technical, fundamentals

VERSION = 'financial-evidence-v1'


def unit(metric):
    if metric.endswith('_pct') or metric.endswith('_pp'):
        return 'percentage points' if metric.endswith('_pp') else '%'
    if metric in ('volume','obv'):
        return 'shares'
    if metric in ('rsi_14','adx_14','plus_di_14','minus_di_14'):
        return 'index points'
    return 'ratio' if metric in ('beta','sharpe_zero_rf','relative_volume','return_zscore') else 'USD'


def evidence_for(results):
    found = {}
    def add(domain,company,metric,value,units,period,**extra):
        if isinstance(value,bool) or isinstance(value,float) and not math.isfinite(value):
            return
        body=dict(domain=domain,company=company,metric=metric,value=value,unit=units,
                  period=str(period or 'unknown'),available=value is not None,**extra)
        item=Evidence(id='ev_'+digest([VERSION,body])[:24],**body)
        found[item.id]=item
    for result in results:
        if result.status not in ('ok','unavailable'):
            continue
        for ticker,data in result.data.items():
            if result.name.startswith('filing_'):
                from backend.filings.contracts import FilingPassage
                for raw in data.get('passages',[])[:10]:
                    try:passage=FilingPassage.model_validate(raw)
                    except (ValueError,TypeError):continue
                    if passage.ticker!=ticker:continue
                    item=Evidence(id=passage.evidence_id,domain='fundamental',company=ticker,metric='filing_passage',
                        value=passage.original_text,unit='exact canonical excerpt',period=passage.report_date or passage.filed,
                        kind='filing_disclosure',available=True,provenance=passage.model_dump(mode='json'),
                        definition='Attributed filing evidence only. Company and management claims are not independently established facts; exact matching does not guarantee semantic entailment.')
                    found[item.id]=item
                continue
            if result.name in ('valuation_dcf','valuation_inputs'):
                assumptions=data.get('assumptions',{})
                values=data.get('values',{})
                for metric,key,units in [('valuation_value_per_share','value_per_share',assumptions.get('currency','USD')+'/share'),
                                          ('valuation_difference_from_reference_pct','difference_from_reference_pct','%')]:
                    add('fundamental',ticker,metric,values.get(key),units,assumptions.get('valuation_date',data.get('analysis_cutoff')),
                        kind='hypothetical',reason=data.get('reason') or 'Explicit user cash-flow and rate assumptions plus a dated reference are required',
                        definition='Deterministic model result conditional on user assumptions; not a forecast or recommendation.',
                        provenance={'methodology_version':data.get('methodology_version'),'assumptions':assumptions,'basis':'hypothetical',
                                    'warnings':data.get('warnings',[])})
                continue
            if result.domain=='technical':
                rows = data.get('series') or [data.get('latest') or {}]
                for row in rows[-3:]:
                    for metric,value in row.items():
                        if metric in ('date','valid','session_status','observed_at'):
                            continue
                        definition=technical.METHOD['formulas'].get(metric,technical.METHOD['limitations'])
                        add('technical',ticker,metric,value,unit(metric),row.get('date'),
                            definition=definition,reason='Insufficient or invalid stored history' if value is None else '',
                            provenance={'provider':'stored Yahoo OHLCV','observed_at':row.get('observed_at'),
                                        'session_status':row.get('session_status'),'price_basis':technical.METHOD['price_basis']})
                for event in data.get('events',[])[-10:]:
                    add('technical',ticker,'crossover_event',str(event),'event',event.get('date'),
                        provenance={'methodology':technical.METHOD['cutoff']},definition='Historical event; not a trading recommendation.')
            elif result.domain=='fundamental':
                for row in [data,*(data.get('history') or [])]:
                    for metric,calc in (row.get('metrics') or {}).items():
                        ids=calc.get('observation_ids',[])
                        add('fundamental',ticker,metric,calc.get('value'),calc.get('unit','unknown'),
                            f"{row.get('period_start','unknown')} / {row.get('period_end','unknown')} ({data.get('period','unknown')})",
                            kind='reported_financial' if metric in ('revenue','net_income','cash','assets','equity','eps_diluted') and len(set(ids))==1 else 'calculated',
                            reason=calc.get('reason') or '',definition=calc.get('definition') or fundamentals.DEFINITIONS.get(metric,''),
                            provenance={'observation_ids':ids,'sources':[s for s in data.get('sources') or [] if s['id'] in ids],
                                        'input_periods':calc.get('input_periods',[]),'currency':data.get('currency'),
                                        'market_snapshot':data.get('market_snapshot'), 'market_snapshot_id':calc.get('market_snapshot_id'),
                                        'synthetic':data.get('synthetic',False),'retrieved_at':data.get('retrieved_at')})
            elif result.domain=='risk':
                for row in data.get('stocks',[]):
                    for metric,value in row.items():
                        if metric in ('ticker','status','return_observations','volume_anomaly'):
                            continue
                        add('risk',row['ticker'],metric,value,unit(metric),data.get('as_of'),
                            reason='Insufficient aligned history or zero variance' if value is None else '',
                            definition=data.get('methodology',''),
                            provenance={k:data.get(k) for k in ('start','as_of','sessions','window','benchmark','methodology')})
                for company,others in data.get('correlations',{}).items():
                    for other,value in others.items():
                        if other!=company:
                            add('risk',company,'correlation_'+other,value,'correlation',data.get('as_of'),
                                provenance={'other_company':other,'window':data.get('window')},
                                definition='Historical co-movement is not causation.')
            elif result.domain=='news':
                for article in data.get('articles',[]):
                    add('news',ticker,'reported_event',article['title'],'article',article['published_date'],
                        kind='reported_news',provenance=article,
                        definition='Reported event; an excerpt does not establish what caused a price move.')
    return sorted(found.values(),key=lambda e:(e.domain,e.company,e.period,e.metric))


INTERPRETATIONS = {
    'filing_quote':'Attributed filing excerpt; evidence-only, no independently verified qualitative conclusion.',
    'valuation_context':'Use this disclosure to review explicit assumptions; it supplies no numerical forecast.',
    'observe':'This is a stored observation, not a forecast.',
    'valuation_conditional':'This hypothetical value depends on explicit user cash-flow, rate and bridge assumptions; it is not a market forecast or price target.',
    'missing':'This measure is unavailable; do not infer a value from the missing inputs.',
    'above_average':'Price is above this historical moving average. Trend position can change and is not a buy signal.',
    'below_average':'Price is below this historical moving average. Weak trend position can persist and is not a sell instruction.',
    'momentum_high':'Momentum is above the conventional upper RSI threshold. Strong readings can persist; reversal is not guaranteed.',
    'momentum_low':'Momentum is below the conventional lower RSI threshold. Weak readings can persist; a rebound is not guaranteed.',
    'growth_positive':'Reported comparable-period growth is positive. Growth alone does not establish investment quality or future stock returns.',
    'growth_negative':'Reported comparable-period growth is negative. Check fiscal comparability and the business context before extrapolating.',
    'cash_generation':'Operating cash flow exceeds capital expenditures under this metric. Working-capital timing can affect the result.',
    'cash_burn':'Free cash flow is negative under this convention. Investment spending and working-capital timing require further context.',
    'profitable':'Reported net income is positive. Accounting profit is distinct from operating cash flow and investor returns.',
    'loss':'Reported net income is negative. Ordinary earnings multiples may be undefined; examine the reporting period and business context.',
    'high_sensitivity':'Historical beta exceeds unity relative to the selected benchmark. It is not a forecast of future losses or gains.',
    'risk_context':'Historical risk depends on the window, benchmark, and assumptions. It does not guarantee future outcomes.',
    'learn':'Interpret this measure together with its definition and limitations.',
}


def allowed(e, name):
    if e.kind=='filing_disclosure':return e.available and name in ('filing_quote','valuation_context')
    if name in ('filing_quote','valuation_context'):return False
    if name=='missing': return not e.available
    if not e.available: return False
    if name=='valuation_conditional':return e.kind=='hypothetical' and e.metric.startswith('valuation_')
    if name in ('observe','learn'): return True
    v=e.value
    if not isinstance(v,(float,int)): return False
    if name in ('above_average','below_average'):
        return e.domain=='technical' and e.metric.startswith('distance_') and (v>0 if name=='above_average' else v<0)
    if name in ('momentum_high','momentum_low'):
        return e.metric=='rsi_14' and (v>70 if name=='momentum_high' else v<30)
    if name in ('growth_positive','growth_negative'):
        return ('growth' in e.metric or e.metric=='revenue_cagr') and (v>0 if name=='growth_positive' else v<0)
    if name in ('cash_generation','cash_burn'):
        return e.metric=='free_cash_flow' and (v>0 if name=='cash_generation' else v<0)
    if name in ('profitable','loss'):
        return e.metric=='net_income' and (v>0 if name=='profitable' else v<0)
    if name=='high_sensitivity': return e.domain=='risk' and e.metric=='beta' and v>1
    return name=='risk_context' and e.domain=='risk'


def validate_findings(items, eligible, domain, origin):
    evidence={e.id:e for e in eligible if e.domain==domain}
    accepted=[]; rejected=[]
    if not isinstance(items,list): return [],['Findings must be a list']
    for item in items[:12]:
        if not isinstance(item,dict) or set(item)-{'evidence_id','company','interpretation','topic','evidence_quote'}:
            rejected.append('Unsupported finding fields, numerical claim, or free-form prose'); continue
        e=evidence.get(item.get('evidence_id'))
        if not e or item.get('company')!=e.company:
            rejected.append('Ineligible evidence or company mismatch'); continue
        name=item.get('interpretation')
        if e.kind=='filing_disclosure':
            quote=item.get('evidence_quote',e.value)
            if name not in ('filing_quote','valuation_context') or 'topic' in item or not isinstance(quote,str) or not 20<=len(quote)<=8000 or quote not in e.value:
                rejected.append('Unsupported filing claim or non-exact quotation');continue
            attribution=e.provenance
            text=f"{e.company} {attribution['form']} ({attribution['filed']}), {attribution.get('section_heading') or 'unlabeled section'} — attributed filing excerpt: “{quote}” "
            text+='Evidence-only: statements and expectations are attributed to the company/management, not independently established conclusions.'
            if name=='valuation_context':text+=' This may inform review of explicit valuation assumptions; no growth, discount rate, cash flow or price target is inferred.'
            category='quotation'
        elif domain=='news':
            if name!='news_context':
                rejected.append('Unsupported news interpretation'); continue
            source={**e.provenance,'id':e.id}
            interpreted=interpret_evidence({'source_id':e.id,'topic':item.get('topic'),
                                           'evidence_quote':item.get('evidence_quote')},source)
            if not interpreted:
                rejected.append('News excerpt/topic did not validate'); continue
            text=f"{e.company}: {e.value}. Excerpt: {interpreted['evidence_quote']} {interpreted['possible_influence']}"
            category='hypothesis'
        else:
            if 'topic' in item or 'evidence_quote' in item or not allowed(e,name):
                rejected.append('Interpretation predicate does not match the evidence'); continue
            value=f'{e.value:,.4g} {e.unit}' if isinstance(e.value,(int,float)) else str(e.value) if e.available else 'unavailable: '+e.reason
            text=f'{e.company} {e.metric}: {value}. Period/session: {e.period}. {INTERPRETATIONS[name]}'
            if name=='learn': text+=' '+e.definition
            category='hypothesis' if e.kind=='hypothetical' else 'fact' if name in ('observe','missing') else 'interpretation'
            if e.kind=='hypothetical':text='Hypothetical valuation: '+text
        fid='finding_'+digest([e.id,name,text])[:24]
        if not any(f.id==fid for f in accepted):
            accepted.append(Finding(id=fid,domain=domain,company=e.company,evidence_ids=[e.id],
                interpretation=name,text=text,origin=origin,category=category))
    return accepted,rejected


def fallback(eligible,domain):
    items=[{'evidence_id':e.id,'company':e.company,'interpretation':'filing_quote'} for e in eligible
           if e.domain==domain and e.kind=='filing_disclosure'][:6]
    priorities=['valuation_value_per_share','valuation_difference_from_reference_pct','distance_sma_200_pct','rsi_14','macd','adx_14','atr_14','obv',
                'revenue_growth_yoy','free_cash_flow','net_margin','net_income','revenue',
                'debt_to_equity','current_ratio','trailing_pe','beta','annualized_volatility_pct',
                'max_drawdown_pct','sharpe_zero_rf','relative_return_pp','cumulative_return_pct']
    rank={metric:index for index,metric in enumerate(priorities)}
    latest={}
    for e in sorted(eligible,key=lambda e:e.period,reverse=True):
        if e.domain==domain and domain!='news' and e.kind!='filing_disclosure': latest.setdefault((e.company,e.metric),e)
    companies=sorted({e.company for e in latest.values()})
    groups={company:sorted([e for e in latest.values() if e.company==company],
                key=lambda e:(not e.available,rank.get(e.metric,100),e.metric)) for company in companies}
    for index in range(8):
        for company in companies:
            if index>=len(groups[company]): continue
            e=groups[company][index]
            name=next((n for n in INTERPRETATIONS if n not in ('observe','learn','missing','risk_context') and allowed(e,n)),
                      'learn' if e.available else 'missing')
            items.append({'evidence_id':e.id,'company':e.company,'interpretation':name})
            if len(items)==12: break
        if len(items)==12: break
    return validate_findings(items,eligible,domain,'deterministic_fallback')[0]
