"""Deterministic domain selection; no model-generated tools or unrestricted plans."""
import os
import re
from backend import universe
from backend.question_routing import intents, NEWS, ACRONYMS
from backend.research import normalize_question
from backend.agents.state import Plan, ResearchRequest

PATTERNS = {
    'technical': r'technical|momentum|trend|moving average|rsi|macd|bollinger|atr|adx|obv|crossover|support|resistance|stochastic|williams|\bcci\b|\broc\b|\bcmf\b|chart pattern|breakout|breakdown',
    'fundamental': r'fundamental|profitability|financial (?:health|strength)|revenue|earnings|cash flow|valuation|debt|liquidity|balance sheet|income statement|business performance|p/e|\bdcf\b|intrinsic|margin of safety|dividend discount',
    'risk': r'risk|volatility|beta|sharpe|drawdown|correlation|benchmark|relative volume|returns?',
    'news': NEWS + r'|sentiment|coverage distribution|financial events|developments|why .* (?:decline|fall|rise|move)|earnings announcement',
}


def plan(engine, request: ResearchRequest) -> Plan:
    question = normalize_question(request.question)
    from backend.filings.service import QUALITATIVE
    from backend.valuation_education import lesson
    if lesson(question) and request.valuation is None and not request.domains:
        return Plan(route='direct',objective=question,reason='Provider-free investing education')
    names = universe.names(engine)
    if os.getenv('DATA_MODE') == 'demo':
        names['DEMO'] = 'DEMO Learning Company'
    mentioned = [ticker for ticker, name in names.items() if
        re.search(r'\b'+re.escape(ticker)+r'\b', question, re.I if len(ticker)>2 else 0) or
        re.search(r'\b'+re.escape(name.split()[0])+r'\b', question, re.I)]
    companies = request.companies or mentioned
    unknown = set(request.companies) - names.keys()
    symbols = re.findall(r'\$([A-Za-z]{1,8})\b|\b([A-Z]{2,8})\b',question)
    unknown |= {(a or b).upper() for a,b in symbols} - set(names) - set(universe.BENCHMARKS) - ACRONYMS - {'SEC'} - {
        names[t].split()[0].upper() for t in mentioned if names[t]
    }
    base = dict(objective=question, companies=companies[:4])
    if request.companies and set(mentioned)-set(request.companies):
        return Plan(**base,route='clarification',reason='Question companies conflict with explicit company scope')
    if unknown or len(companies)>4:
        return Plan(**base,route='clarification',reason='Select at most four monitored companies; unsupported symbols: '+', '.join(sorted(unknown)))
    broad = re.search(r'\banaly[sz]e\b|analysis|comprehensive|financial strength|financial health|profitability|momentum|trend|relationship|together',question,re.I)
    educational = not companies and re.search(r'what does|what is|define|explain|how should i interpret',question,re.I)
    if intents(question) and (not broad or educational) and not request.domains and request.valuation is None and not QUALITATIVE.search(question):
        return Plan(**base,route='direct',reason='Existing deterministic financial answer')
    if not companies:
        return Plan(**base,route='clarification',reason='Specify up to four monitored companies')
    if request.cutoff is None and re.search(r'\bas of\b|\b20\d{2}\b|last year|last month',question,re.I):
        return Plan(**base,route='clarification',reason='Supply a timezone-aware historical cutoff field')
    if re.search(r'\b(?:this|last|past) (?:week|month|year)\b',question,re.I):
        return Plan(**base,route='clarification',reason='For broad research, use explicit cutoff and session fields and remove the relative-period phrase')
    if request.valuation is not None:
        return Plan(**base,route='workflow',domains=request.domains or ['fundamental'],reason='Valuation uses explicit user-owned assumptions in Fundamental analysis')
    domains = request.domains or [domain for domain, pattern in PATTERNS.items() if re.search(pattern,question,re.I)]
    from backend.filings.service import QUALITATIVE
    if not request.domains and QUALITATIVE.search(question) and 'fundamental' not in domains:
        domains.insert(0,'fundamental')
    if not request.domains and re.search(r'comprehensive|full analysis',question,re.I):
        domains = list(PATTERNS)
    if not domains:
        return Plan(**base,route='clarification',reason='Specify technical, fundamental, risk, or news research')
    return Plan(**base,route='workflow',domains=domains,reason='Only requested financial domains are selected')
