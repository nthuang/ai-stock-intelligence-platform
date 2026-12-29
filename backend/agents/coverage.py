"""Bounded selection for the four existing specialists. All facts stay server-owned."""
import re
from backend.agents.validation import INTERPRETATIONS, allowed, validate_findings
from backend.evidence import TOPICS, normalize


def requested(question, domain):
    rules = {
        'technical': [('trend|momentum|technical', 'trend_structure'), ('rsi|momentum','rsi_14'),
                      ('moving average|trend|sma','distance_sma_200_pct'), ('macd','macd_histogram')],
        'fundamental': [('dcf|hypothetical','valuation_value_per_share'),
                        ('dcf|hypothetical','valuation_difference_from_reference_pct'),
                        ('revenue|growth','revenue_growth_yoy'), ('revenue','revenue'),
                        ('margin|profitab','net_margin'), ('operating margin','operating_margin'),
                        ('financial health|liquidity','current_ratio'), ('cash flow','free_cash_flow'),
                        ('valuation context|p/e','trailing_pe')],
        'news': [('news|headline|developments','reported_event'), ('sentiment|tone','sentiment_coverage_articles'),
                 ('sentiment|tone','sentiment_rolling_signed_index')],
        'risk': [('volatility|risk','annualized_volatility_pct'),('beta|risk','beta'),
                 ('drawdown|risk','max_drawdown_pct'),('relative|benchmark|spy','relative_return_pp')]
    }
    result=[metric for pattern,metric in rules[domain] if re.search(pattern,question,re.I)]
    if domain=='technical' and re.search('comprehensive',question,re.I):
        result.extend(['trend_structure','rsi_14','distance_sma_200_pct'])
    return list(dict.fromkeys(result))


def choices(e):
    if not e.available:
        return ['missing']
    if e.domain=='news':
        return ['sentiment_observation'] if e.metric.startswith('sentiment_') else ['news_context']
    if e.kind=='hypothetical':
        return ['valuation_conditional']
    return [name for name in INTERPRETATIONS if name!='learn' and allowed(e,name)]


def compact_rows(candidates,question,domain):
    priority=requested(question,domain)
    rows=[]
    seen={}
    for e in sorted(candidates,key=lambda e:e.period,reverse=True):
        # Keep a period comparison and individual sources, with a per-company bound.
        limit=4 if e.metric in ('filing_passage','reported_event','sentiment_label') else 2
        if seen.get(e.metric,0)>=limit:
            continue
        seen[e.metric]=seen.get(e.metric,0)+1
        rows.append(e)
    def rank(e):
        if e.metric in priority:return priority.index(e.metric)
        if e.kind in ('filing_disclosure','hypothetical'):return len(priority)
        if e.metric=='sentiment_label':return len(priority)+1
        return len(priority)+2
    if re.search('comprehensive|full analysis',question,re.I):
        priority.extend(['trend_structure','rsi_14','distance_sma_200_pct','revenue_growth_yoy',
                         'net_margin','current_ratio','market_cap','free_cash_flow','reported_event'])
    if domain=='fundamental':
        priority.extend(['revenue_growth_yoy','net_margin','free_cash_flow'])
    return sorted(rows,key=rank)[:16]


def headline(e):
    # Only actual source text with an existing approved topic can be promoted.
    content=normalize(e.provenance.get('content'))
    for topic,(pattern,_) in TOPICS.items():
        match=re.search(pattern,content,re.I)
        if match:
            start=max(0,match.start()-100)
            return dict(interpretation='news_context',topic=topic,evidence_quote=content[start:start+260])
    return None


def verified_details(state,findings):
    used={i for f in findings for i in f.evidence_ids}
    details=[]
    for company in state.plan.companies:
        for domain in state.plan.domains:
            evidence=sorted([e for e in state.evidence if e.company==company and e.domain==domain],
                            key=lambda e:e.period,reverse=True)
            for metric in requested(state.request.question,domain):
                count=2 if metric in ('net_margin','operating_margin','reported_event') else 1
                for e in (e for e in evidence if e.metric==metric):
                    if count==0:break
                    if e.id in used:
                        count-=1
                        continue
                    fields=headline(e) if metric=='reported_event' else dict(interpretation=choices(e)[0])
                    if not fields:continue
                    facts,_=validate_findings([dict(company=company,evidence_id=e.id,**fields)],
                                              evidence,domain,'deterministic_fallback')
                    if facts:
                        details.append(facts[0].model_dump(mode='json'))
                        count-=1
    return details


def comparisons(state):
    mixed=[]
    conflicts=[]
    for ticker in state.plan.companies:
        rows=[e for e in state.evidence if e.company==ticker and e.available]
        latest={e.metric:e for e in sorted(rows,key=lambda x:x.period)}
        growth=latest.get('revenue_growth_yoy')
        relative=latest.get('relative_return_pp')
        if growth and relative and growth.value*relative.value<0:
            mixed.append({'company':ticker,'evidence_ids':[growth.id,relative.id],
                'text':f'{ticker} revenue growth and benchmark-relative returns have opposite signs. Fiscal growth and market performance measure different periods and can coexist.'})
        grouped={}
        for e in rows:
            if e.kind!='reported_financial' or not isinstance(e.value,(float,int)):continue
            key=(e.metric,e.period,e.unit,e.provenance.get('currency'))
            other=grouped.setdefault(key,e)
            if other.value!=e.value:
                conflicts.append({'company':ticker,'evidence_ids':[other.id,e.id],
                    'text':f'{ticker} has different reported values for {e.metric} in {e.period}. Review source revisions before drawing a conclusion.'})
    return mixed,conflicts
