"""Compiled LangGraph orchestration; calculations and policy remain framework-independent."""
from dataclasses import dataclass,field
from datetime import datetime,timezone
from time import monotonic
from typing import Annotated,TypedDict
import os
import re

from fastapi.encoders import jsonable_encoder
from langgraph.graph import StateGraph,START,END
from langgraph.runtime import Runtime
from langgraph.errors import GraphRecursionError
from langsmith import tracing_context
from backend.agents.state import ResearchRequest,ResearchState,Limits,Plan,ExecutionEvent,ToolResult,AnalystResult
from backend.agents.supervisor import plan
from backend.agents.tools import ToolRegistry
from backend.agents.framework_tools import scoped_tools
from backend.agents.budgets import Budget
from backend.agents import provider,cache
from backend.agents.analysts import investigate
from backend.agents.validation import evidence_for
from backend.agents.synthesizer import synthesize
from backend.question_routing import answer

DOMAINS=('technical','fundamental','risk','news')


def merge_domains(left,right):
    """Associative keyed reducer; branches own distinct domains, merge in stable order."""
    return dict(sorted({**left,**right}.items()))


class WorkflowState(TypedDict,total=False):
    request: dict
    limits: dict
    report_state: dict
    collected: Annotated[dict,merge_domains]
    collection_events: Annotated[dict,merge_domains]
    cache_status: str
    parallel: bool
    thread_id: str
    graph_version: str
    cache_key: str | None
    accepted_at: str
    filing_snapshot: dict


@dataclass
class ExecutionContext:
    engine: object
    started: float=field(default_factory=monotonic)
    budget: Budget | None=None
    journal: object=None
    cancel: object=None
    registries: dict=field(default_factory=dict)
    cache_lease: object=None
    cache_connection: object=None
    cache_key: str | None=None
    private_portfolio: dict | None=None

    def registry(self,domain,report):
        if domain not in self.registries:
            self.registries[domain]=ToolRegistry(self.engine,report,self.budget,private_portfolio=self.private_portfolio)
        return self.registries[domain]

    def close(self):
        if self.cache_lease is not None:
            self.cache_lease.__exit__(None,None,None)
            self.cache_lease=None


def report_of(state):
    return ResearchState.model_validate(state['report_state'])


def save(report,**updates):
    return {'report_state':report.model_dump(mode='json'),**updates}


def resolve_limits(limits=None):
    return Limits.model_validate(limits or
        ({'llm_calls':6,'steps':32,'seconds':90} if provider.enabled() else {}))


def validate_request(state,runtime: Runtime[ExecutionContext]):
    request=ResearchRequest.model_validate(state['request'])
    limits=resolve_limits(state.get('limits'))
    accepted=datetime.fromisoformat(state['accepted_at']) if state.get('accepted_at') else datetime.now(timezone.utc)
    report=ResearchState(request=request,plan=Plan(route='clarification',objective=request.question,reason='Awaiting supervisor'),
        analysis_cutoff=request.cutoff or accepted,started_at=accepted,limits=limits,
        filing_snapshot=state.get('filing_snapshot',{}),
        **({'research_id':state['thread_id']} if state.get('thread_id') else {}))
    runtime.context.budget=Budget(limits,journal=runtime.context.journal,started_at=report.started_at,cancel=runtime.context.cancel)
    return save(report,parallel=runtime.context.engine.dialect.name=='postgresql' and os.getenv('RESEARCH_PARALLEL','true').lower()=='true')


def supervise(state,runtime: Runtime[ExecutionContext]):
    report=report_of(state)
    if runtime.context.private_portfolio:
        report.plan=Plan(route='workflow',companies=[runtime.context.private_portfolio['scope']],domains=['risk'],
            objective=report.request.question,reason='Authorized read-only portfolio snapshot in the existing Quantitative specialist')
    else:report.plan=plan(runtime.context.engine,report.request)
    return save(report)


def route_plan(state):
    report=report_of(state)
    if report.plan.route!='workflow':return report.plan.route
    if not state['parallel']:return report.plan.domains[0]+'_evidence'
    return [domain+'_evidence' for domain in report.plan.domains]


def direct_answer(state,runtime: Runtime[ExecutionContext]):
    report=report_of(state)
    request=report.request.model_copy(update={'question':report.request.question+' '+' '.join(report.request.companies)})
    if request.market_mode=='strict' and not request.cutoff:
        request=request.model_copy(update={'cutoff':report.analysis_cutoff})
    report.direct_answer=jsonable_encoder(answer(runtime.context.engine,request))
    report.status='direct'
    return save(report)


def clarify(state,runtime):
    report=report_of(state);report.status='clarification';report.warnings.append(report.plan.reason)
    return save(report)


def evidence_node(domain):
    def collect(state,runtime: Runtime[ExecutionContext]):
        from backend import news
        report=report_of(state);ctx=runtime.context;started=monotonic()
        registry=ctx.registry(domain,report)
        results=[]
        sentiment=domain=='news' and bool(re.search(r'sentiment|coverage distribution|financial events',report.request.question,re.I))
        if domain=='news' and not sentiment and os.getenv('DATA_MODE') != 'stored' and (not provider.enabled() or news.availability()):
            results.append(ToolResult(name='news',domain=domain,status='unavailable',
                message='News provider access disabled or unavailable; no external request made.'))
        else:
            name={'technical':'technical_summary','fundamental':'fundamental_summary','risk':'risk_metrics','news':'financial_news'}[domain]
            if domain=='risk' and ctx.private_portfolio:name='portfolio_risk'
            if sentiment:name='news_sentiment'
            if domain=='fundamental' and re.search(r'\bdcf\b|intrinsic|valuation assumptions|reverse dcf',report.request.question,re.I) and report.request.valuation is None:
                name='valuation_inputs'
            tools=scoped_tools(registry,domain)
            result=ToolResult.model_validate(tools[name].invoke({'companies':report.plan.companies}))
            results.append(result)
            if (sentiment and os.getenv('DATA_MODE') == 'stored' and
                    re.search(r'\b(news|headlines)\b', report.request.question, re.I)):
                results.append(ToolResult.model_validate(tools['financial_news'].invoke({'companies':report.plan.companies})))
            if domain=='fundamental' and report.request.valuation is not None:
                results.append(ToolResult.model_validate(tools['valuation_dcf'].invoke({'companies':report.plan.companies})))
            if domain=='fundamental':
                from backend.filings.service import QUALITATIVE
                available_demo=os.getenv('DATA_MODE')!='demo' or 'DEMO' in report.plan.companies
                if QUALITATIVE.search(report.request.question) and available_demo:
                    results.append(ToolResult.model_validate(tools['filing_search'].invoke({'companies':report.plan.companies})))
            if result.status=='ok' and domain in ('technical','fundamental') and re.search(
                    r'history|historical|crossovers?|over time|statement trends|margins?.*(?:change|compare)|(?:compare|change).*margins?',report.request.question,re.I):
                results.append(ToolResult.model_validate(tools[domain+'_history'].invoke({'companies':report.plan.companies})))
        event=ExecutionEvent(domain=domain,action='evidence collection',status=results[-1].status,
                             elapsed_ms=round((monotonic()-started)*1000,2))
        return {'collected':{domain:[r.model_dump(mode='json') for r in results]},
                'collection_events':{domain:event.model_dump(mode='json')}}
    return collect


def next_evidence(domain):
    def route(state):
        if state['parallel']:return 'cache_lookup'
        domains=report_of(state).plan.domains;index=domains.index(domain)+1
        return domains[index]+'_evidence' if index<len(domains) else 'cache_lookup'
    return route


def cache_lookup(state,runtime: Runtime[ExecutionContext]):
    report=report_of(state);ctx=runtime.context
    report.results=[ToolResult.model_validate(r) for domain in report.plan.domains for r in state['collected'][domain]]
    report.events=[ExecutionEvent.model_validate(state['collection_events'][domain]) for domain in report.plan.domains]
    status='miss'
    if provider.enabled():
        try:
            ctx.cache_key=cache.key_for(report)
            guard = provider.dashboard()
            if guard:
                from backend.news_cache import digest
                ctx.cache_key = digest(['private-ask-v1', ctx.cache_key])
            ctx.cache_lease=cache.singleflight(guard.db if guard else ctx.engine,ctx.cache_key)
            ctx.cache_connection=ctx.cache_lease.__enter__()
            if ctx.cache_connection is None:
                status='busy';report.warnings.append('Equivalent research is in progress; retry to use its cache')
            else:
                cached=cache.read(ctx.cache_connection,ctx.cache_key)
                if cached:
                    report.analysts=[AnalystResult.model_validate(a) for a in cached['analysts']]
                    report.results=[ToolResult.model_validate(r) for r in cached['results']]
                    report.report={**cached['report'],'analysis_cutoff':report.analysis_cutoff.isoformat()}
                    report.cache_hit=True;status='hit'
        except Exception as exc:
            status='error';report.warnings.append('Research cache unavailable ('+type(exc).__name__+')')
    return save(report,cache_status=status,cache_key=ctx.cache_key)


def route_cache(state):
    if state['cache_status']!='miss':return 'final_report'
    return report_of(state).plan.domains[0]+'_analyst'


def analyst_node(domain):
    def analyze(state,runtime: Runtime[ExecutionContext]):
        report=report_of(state);ctx=runtime.context;started=monotonic()
        results=[r for r in report.results if r.domain==domain];before=len(results)
        analyst,_=investigate(ctx.engine,report,ctx.registry(domain,report),ctx.budget,domain,results)
        report.results.extend(results[before:]);report.analysts.append(analyst)
        report.events.append(ExecutionEvent(domain=domain,action='specialist interpretation',status=analyst.status,
                                           elapsed_ms=round((monotonic()-started)*1000,2)))
        return save(report)
    return analyze


def next_analyst(domain):
    def route(state):
        domains=report_of(state).plan.domains;index=domains.index(domain)+1
        return domains[index]+'_analyst' if index<len(domains) else 'synthesis'
    return route


def synthesis(state,runtime: Runtime[ExecutionContext]):
    report=report_of(state);ctx=runtime.context
    report.evidence=evidence_for(report.results)
    report.report=synthesize(ctx.engine,report,ctx.budget)
    if ctx.cache_connection is not None:
        try:cache.write(ctx.cache_connection,ctx.cache_key,report)
        except Exception as exc:report.warnings.append('Research cache write unavailable ('+type(exc).__name__+')')
    return save(report)


def final_report(state,runtime: Runtime[ExecutionContext]):
    from backend.market_history import policy
    report=report_of(state);ctx=runtime.context
    report.usage=ctx.budget.usage.model_copy(deep=True)
    if report.plan.route=='workflow':
        report.evidence=evidence_for(report.results)
        report.generation_mode='groq_selected_server_rendered' if any(f.origin=='groq' for a in report.analysts for f in a.findings) else 'deterministic_fallback'
        statuses=[r.status for r in report.results]
        report.status='completed' if statuses and all(s=='ok' for s in statuses) else 'partial' if 'ok' in statuses else 'unavailable'
        if any(a.status!='completed' for a in report.analysts) and report.status=='completed':report.status='partial'
        if not report.analysts:report.status='unavailable'
        for result in report.results:
            if result.name=='risk_metrics':
                report.warnings.extend(q['warning'] for q in result.data.get('comparison',{}).get('data_quality',[]))
        report.warnings.extend([
            'Model-selected findings are predicate-validated and server-rendered; rejected claims are never displayed.',
            policy(report.request.market_mode,report.analysis_cutoff)['notice']+' Historical research excludes current valuations; current research uses only cached snapshots dated by the captured cutoff.',
            'Deadline checks are cooperative between reads; running database calls are not forcibly interrupted.',
        ])
    report.elapsed_ms=round((monotonic()-ctx.started)*1000,2)
    return save(report)


def build_graph(*,checkpointer=None,interrupt_after=None):
    from backend.agents.events import observed
    builder=StateGraph(WorkflowState,context_schema=ExecutionContext)
    def add(name,function):builder.add_node(name,observed(name,function))
    add('validate_request',validate_request)
    add('supervisor',supervise)
    add('direct',direct_answer)
    add('clarification',clarify)
    add('cache_lookup',cache_lookup)
    add('synthesis',synthesis)
    add('final_report',final_report)
    for domain in DOMAINS:
        add(domain+'_evidence',evidence_node(domain))
        add(domain+'_analyst',analyst_node(domain))
        builder.add_conditional_edges(domain+'_evidence',next_evidence(domain),[d+'_evidence' for d in DOMAINS if d!=domain]+['cache_lookup'])
        builder.add_conditional_edges(domain+'_analyst',next_analyst(domain),[d+'_analyst' for d in DOMAINS if d!=domain]+['synthesis'])
    builder.add_edge(START,'validate_request');builder.add_edge('validate_request','supervisor')
    builder.add_conditional_edges('supervisor',route_plan,['direct','clarification']+[d+'_evidence' for d in DOMAINS])
    builder.add_edge('direct','final_report');builder.add_edge('clarification','final_report')
    builder.add_conditional_edges('cache_lookup',route_cache,['final_report']+[d+'_analyst' for d in DOMAINS])
    builder.add_edge('synthesis','final_report');builder.add_edge('final_report',END)
    return builder.compile(checkpointer=checkpointer,interrupt_after=interrupt_after,name='financial_research')


WORKFLOW=build_graph()


def run(engine,request,*,limits=None,graph_limit=32,on_event=None,cancel=None,thread_id=None,private_portfolio=None):
    from backend.agents.checkpointing import enabled,execute
    if enabled() and private_portfolio is None:return execute(engine,request,limits=limits,on_event=on_event,cancel=cancel,thread_id=thread_id)
    request=ResearchRequest.model_validate(request.model_dump() if isinstance(request,ResearchRequest) else request)
    from backend.filings.service import pin_for_request
    filing_snapshot=pin_for_request(engine,request)
    limits=limits.model_dump() if isinstance(limits,Limits) else limits
    ctx=ExecutionContext(engine,cancel=cancel,private_portfolio=private_portfolio)
    # Custom streaming needs a waiter worker in addition to the graph task.
    # SQLite remains sequential through conditional edges, not executor starvation.
    concurrency=4 if engine.dialect.name=='postgresql' and os.getenv('RESEARCH_PARALLEL','true').lower()=='true' else 2
    output=None
    try:
        with tracing_context(enabled=False):
            for mode,value in WORKFLOW.stream({'request':request.model_dump(mode='json'),'limits':limits or {},'collected':{},'collection_events':{},'filing_snapshot':filing_snapshot,
                    **({'thread_id':thread_id} if thread_id else {})},
                    config={'recursion_limit':min(32,max(1,graph_limit)),'max_concurrency':concurrency,'callbacks':[]},
                    context=ctx,stream_mode=['values','custom']):
                if mode=='values':output=value
                elif on_event:on_event(value)
        return report_of(output)
    except GraphRecursionError:
        if output and output.get('report_state'):
            report=report_of(output);report.status='partial' if report.results else 'unavailable'
            report.warnings.append('LangGraph execution step limit reached')
            report.usage=ctx.budget.usage.model_copy(deep=True)
            return report
        raise
    finally:
        ctx.close()
