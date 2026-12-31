"""Closed read-only registry. Dates and scope come from the validated research request."""
import os
from datetime import timedelta
from typing import Annotated,Literal

from fastapi.encoders import jsonable_encoder
from pydantic import Field,StringConstraints
from backend import technical, fundamentals, quantitative
from backend.agents.state import Contract, ToolResult
from backend.agents.budgets import BudgetExceeded
from backend.market_calendar import year_schedule

OWNERS = {'technical_summary':'technical', 'technical_history':'technical',
          'fundamental_summary':'fundamental', 'fundamental_history':'fundamental',
          'risk_metrics':'risk', 'financial_news':'news', 'valuation_inputs':'fundamental', 'valuation_dcf':'fundamental'}
OWNERS.update({name:'fundamental' for name in ('filing_search','filing_list','filing_section','filing_compare')})
OWNERS.update({name:'technical' for name in ('technical_structure','technical_patterns','technical_volume','technical_volatility','technical_breakouts')})
OWNERS.update({name:'news' for name in ('news_sentiment','news_sentiment_history','news_events','news_sentiment_comparison')})
OWNERS.update({name:'risk' for name in ('portfolio_holdings','portfolio_performance','portfolio_risk','portfolio_allocation')})


class ToolCall(Contract):
    name: Literal['technical_summary', 'technical_history', 'fundamental_summary',
                  'fundamental_history', 'risk_metrics', 'financial_news', 'valuation_inputs', 'valuation_dcf',
                  'filing_search','filing_list','filing_section','filing_compare',
                  'technical_structure','technical_patterns','technical_volume','technical_volatility','technical_breakouts',
                  'news_sentiment','news_sentiment_history','news_events','news_sentiment_comparison',
                  'portfolio_holdings','portfolio_performance','portfolio_risk','portfolio_allocation']
    companies: list[str] = Field(min_length=1, max_length=4)
    query: str | None = Field(default=None,max_length=2000)
    accession: str | None = Field(default=None,max_length=64)
    section: str | None = Field(default=None,max_length=160)
    accessions: list[Annotated[str,StringConstraints(max_length=64)]] = Field(default_factory=list,max_length=2)


class ToolRegistry:
    def __init__(self, engine, state, budget,private_portfolio=None):
        self.engine, self.state, self.budget = engine, state, budget
        self.cache = {}
        self.reports = {}
        self.private_portfolio=private_portfolio

    def validate_call(self, domain, call):
        call = ToolCall.model_validate(call.model_dump() if isinstance(call,ToolCall) else call)
        if OWNERS[call.name] != domain or domain not in self.state.plan.domains:
            raise ValueError('Tool is not permitted for this analyst')
        if call.name.startswith('portfolio_') and self.private_portfolio is None:
            raise ValueError('Portfolio tools require a server-authorized runtime snapshot')
        if self.private_portfolio is not None and not call.name.startswith('portfolio_'):
            raise ValueError('Portfolio research is limited to its read-only snapshot tools')
        if len(set(call.companies)) != len(call.companies) or not set(call.companies) <= set(self.state.plan.companies):
            raise ValueError('Tool companies exceed approved research scope')
        if not call.name.startswith('filing_') and (call.query or call.accession or call.section or call.accessions):
            raise ValueError('Filing arguments are not permitted for this tool')
        return call

    def execute(self, domain, call):
        call = self.validate_call(domain,call)
        key = (self.state.request.market_mode, self.state.analysis_cutoff, call.name, tuple(sorted(call.companies)),call.query,call.accession,call.section,tuple(call.accessions))
        try:
            self.budget.reserve(domain, tool=key not in self.cache)
            if key in self.cache:
                return self.cache[key].model_copy(update={'cached':True},deep=True)
            data = self._read(call)
            self.budget.check_deadline()
            available = any(row.get('status') in ('ok','stale') for row in data.values())
            result = ToolResult(name=call.name,domain=domain,status='ok' if available else 'unavailable',
                                data=jsonable_encoder(data),message='' if available else 'No compatible stored observations')
        except BudgetExceeded as exc:
            return ToolResult(name=call.name,domain=domain,status='limited',message=str(exc))
        except Exception as exc:
            # Provider credentials and raw database errors never enter user-visible state.
            result = ToolResult(name=call.name,domain=domain,status='error',message=f'Stored analysis failed ({type(exc).__name__})')
        self.cache[key] = result.model_copy(deep=True)
        return result

    def _read(self, call):
        request, cutoff = self.state.request, self.state.analysis_cutoff
        if call.name.startswith('portfolio_'):
            return {self.private_portfolio['scope']:self.private_portfolio['views'][call.name]}
        if call.name in ('news_sentiment','news_sentiment_history','news_events','news_sentiment_comparison'):
            from backend.sentiment.service import report
            key=('sentiment',tuple(call.companies))
            if key not in self.reports:
                self.reports[key]=report(self.engine,call.companies,start=cutoff-timedelta(days=30),cutoff=cutoff,
                    strict=True,synthetic=request.sentiment_demo,
                    **({'model_version':request.sentiment_model_version} if not request.sentiment_demo else {}))
            data=self.reports[key]
            return {ticker:{**{k:v for k,v in data.items() if k not in ('companies','articles')},
                'company':next((c for c in data.get('companies',[]) if c['ticker']==ticker),{}),
                'articles':[a for a in data.get('articles',[]) if a['ticker']==ticker][-30:]}
                for ticker in call.companies}
        if call.name.startswith('filing_'):
            from backend.filings import service
            snapshot=self.state.filing_snapshot
            if call.name=='filing_list':
                return {ticker:service.catalog(self.engine,ticker,cutoff,snapshot,limit=20) for ticker in call.companies}
            if call.name=='filing_search':
                parameters={key:value for key,value in snapshot.get('parameters',{}).items() if key in ('strategy','top_k','candidates','rrf_k')}
                return {ticker:service.search(self.engine,{**parameters,'query':call.query or request.question,'companies':[ticker]},
                    authorized_companies=self.state.plan.companies,cutoff=cutoff,snapshot=snapshot) for ticker in call.companies}
            result={}
            for ticker in call.companies:
                if call.name=='filing_compare':
                    data=service.compare(self.engine,[ticker],cutoff,snapshot,call.accessions,section=call.section)
                else:
                    found=service.rows(self.engine,[ticker],cutoff,snapshot,accession=call.accession,section=call.section,limit=21)
                    passages=[];characters=0
                    for row in found[:20]:
                        if characters+len(row['original_text'])<=24000:passages.append(row);characters+=len(row['original_text'])
                    data={'status':'ok' if passages else 'unavailable','passages':passages,'truncated':len(found)>len(passages),
                        'corpus_version':snapshot.get('corpus_version'),'model_version':snapshot.get('model_version')}
                result[ticker]=data
            return result
        if call.name in ('valuation_inputs','valuation_dcf'):
            from backend import valuation,valuation_inputs
            if call.name=='valuation_inputs':
                return {ticker:valuation_inputs.prepare(self.engine,ticker,period=request.period,cutoff=cutoff) for ticker in call.companies}
            if request.valuation is None:
                return {ticker:{'status':'unavailable','reason':'Explicit user valuation assumptions required'} for ticker in call.companies}
            if request.valuation.valuation_date!=request.cutoff or len(self.state.plan.companies)!=1:
                raise ValueError('Valuation scope/cutoff mismatch')
            return {ticker:valuation.dcf(request.valuation).model_dump(mode='json') for ticker in call.companies}
        if call.name == 'financial_news':
            from backend import news, news_cache, universe
            from backend.public_demo import active
            if active() or os.getenv('DATA_MODE') == 'stored':
                # Local research never falls back to providers, even on an empty window.
                from backend.sentiment.service import report
                output = {}
                for ticker in call.companies:
                    stored = report(self.engine, [ticker], start=cutoff-timedelta(days=30),
                                    cutoff=cutoff, strict=True, synthetic=active())
                    items = sorted(stored.get('articles', []),
                                   key=lambda a: (a['published_at'], a['id']), reverse=True)
                    articles = [dict(ticker=ticker, title=a['title'], content=a['excerpt'],
                                     url=a['canonical_url'], publisher=a['publisher'],
                                     published_date=a['published_at'].isoformat(),
                                     first_observed_at=a['first_observed_at'].isoformat(),
                                     observation_id=a['id'], content_hash=a['content_hash'],
                                     retrieval_provider=a['provenance']['retrieval_provider'])
                                for a in items if not a['duplicate_coverage'] and news.safe_url(a['canonical_url'])
                                and news.is_article(a['canonical_url'], a['title'], a['excerpt'] or '')][:5]
                    output[ticker] = dict(status='ok' if articles else stored['status'],
                                          articles=articles, source='stored', window_days=30)
                return output
            if news.availability():
                return {ticker:{'status':'unavailable','articles':[]} for ticker in call.companies}
            from backend.screening import closed_session
            session=closed_session(cutoff).isoformat()
            def guard(provider):
                self.budget.reserve('news',news=True,slot=f'{ticker}:{provider}')
                return self.budget.remaining()
            token=news.provider_guard.set(guard)
            companies_token=news.company_context.set(universe.names(self.engine))
            try:
                output={}
                for ticker in call.companies:
                    data=news_cache.get_news(self.engine,ticker,session,request.question,
                        **({'cutoff':cutoff} if request.cutoff else {}))
                    data['articles']=[a for a in data.get('articles',[]) if
                        news.session_article_date(a.get('published_date'),session,cutoff) and
                        news.safe_url(a.get('url'))][:5]
                    output[ticker]=data
                return output
            finally:
                news.provider_guard.reset(token)
                news.company_context.reset(companies_token)
        if call.name == 'risk_metrics':
            from backend.screening import closed_session
            if request.technical_demo:
                from backend.technical_demo import risk
                data=risk(cutoff,request.sessions,request.window)
            else:
                data = quantitative.report(self.engine,request.benchmark,request.sessions,request.window,
                                           as_of=closed_session(cutoff),market_mode=request.market_mode,cutoff=cutoff)
            data['data_quality'] = [q for q in data.get('data_quality',[]) if q['ticker'] in call.companies]
            data['stocks'] = [row for row in data.get('stocks',[]) if row['ticker'] in call.companies]
            data['correlations'] = {ticker:{other:value for other,value in values.items() if other in call.companies}
                                    for ticker,values in data.get('correlations',{}).items() if ticker in call.companies}
            return {'comparison':data}
        kind = OWNERS[call.name]
        result = {}
        for ticker in call.companies:
            key = (kind,ticker,request.market_mode,cutoff)
            if key not in self.reports:
                if kind == 'technical':
                    self.reports[key] = technical.report(self.engine,ticker,cutoff=cutoff,market_mode=request.market_mode,synthetic=request.technical_demo)
                else:
                    self.reports[key] = fundamentals.report(self.engine,ticker,cutoff=cutoff if request.cutoff else None,
                                                           now=cutoff,period=request.period,limit=4)
            report = self.reports[key]
            if kind == 'technical':
                fields = ('market_policy','ticker','status','latest','methodology','availability','analysis_cutoff','observations','synthetic','parameters')
                output = {field:report.get(field) for field in fields}
                analysis=report.get('analysis') or {}
                output['analysis']={**analysis,'pivots':analysis.get('pivots',[])[-20:],
                    'patterns':analysis.get('patterns',[])[-10:],'candlesticks':analysis.get('candlesticks',[])[-10:],
                    'events':analysis.get('events',[])[-20:]}
                if call.name.endswith('history'):
                    output.update(series=report.get('series',[])[-60:],events=report.get('events',[])[-60:])
            else:
                fields = ('ticker','status','reason','metrics','period','period_start','period_end','currency',
                          'sources','retrieved_at','refresh','synthetic','analysis_cutoff','limitations','historical_valuation',
                          'market_snapshot','market_snapshot_id')
                output = {field:report.get(field) for field in fields}
                if call.name.endswith('history'):
                    output['history'] = report.get('history',[])[-4:]
            from backend.news_cache import digest
            output['source_fingerprint']=digest(jsonable_encoder({k:v for k,v in report.items() if k!='analysis_cutoff'}))
            result[ticker] = output
        return result
