"""Bounded specialists, validated evidence and synthesis; simple requests bypass it."""
from datetime import datetime, timezone
import re
from time import monotonic

from fastapi.encoders import jsonable_encoder
from backend.agents.state import ResearchRequest, ResearchState, Limits, ExecutionEvent, ToolResult, AnalystResult
from backend.agents.supervisor import plan
from backend.agents.tools import ToolRegistry
from backend.agents.budgets import Budget
from backend.question_routing import answer
from backend.agents import provider, cache
from backend.agents.analysts import investigate
from backend.agents.validation import evidence_for
from backend.agents.synthesizer import synthesize


def run(engine, request, *, limits=None):
    # Revalidate even model inputs: do not trust model_copy/model_construct bypasses.
    request = ResearchRequest.model_validate(request.model_dump() if isinstance(request,ResearchRequest) else request)
    limits = Limits.model_validate(limits.model_dump() if isinstance(limits,Limits) else limits or
        ({'llm_calls':6,'steps':32,'seconds':90} if provider.enabled() else {}))
    started = monotonic()
    selected = plan(engine,request)
    state = ResearchState(request=request,plan=selected,analysis_cutoff=request.cutoff or datetime.now(timezone.utc),limits=limits)
    if selected.route == 'clarification':
        state.status = 'clarification'
        state.warnings.append(selected.reason)
    elif selected.route == 'direct':
        direct_request = request.model_copy(update={'question':request.question+' '+' '.join(request.companies)})
        direct = answer(engine,direct_request)
        state.status = 'direct'
        state.direct_answer = jsonable_encoder(direct)
    else:
        budget = Budget(limits)
        registries={domain:ToolRegistry(engine,state,budget) for domain in selected.domains}
        def collect(domain):
            domain_started=monotonic()
            registry=registries[domain]
            from backend import news
            results=[]
            if domain=='news' and (not provider.enabled() or news.availability()):
                results.append(ToolResult(name='news',domain=domain,status='unavailable',
                    message='News provider access disabled or unavailable; no external request made.'))
            else:
                name={'technical':'technical_summary','fundamental':'fundamental_summary',
                      'risk':'risk_metrics','news':'financial_news'}[domain]
                result=registry.execute(domain,{'name':name,'companies':selected.companies})
                results.append(result)
                if result.status=='ok' and domain in ('technical','fundamental') and re.search(
                        r'history|historical|crossovers?|over time|statement trends',request.question,re.I):
                    results.append(registry.execute(domain,{'name':domain+'_history','companies':selected.companies}))
            return results,ExecutionEvent(domain=domain,action='evidence collection',status=results[-1].status,
                elapsed_ms=round((monotonic()-domain_started)*1000,2))
        # PostgreSQL readers own separate connections. SQLite StaticPool tests must remain sequential.
        import os
        if engine.dialect.name=='postgresql' and os.getenv('RESEARCH_PARALLEL','true').lower()=='true' and len(selected.domains)>1:
            from concurrent.futures import ThreadPoolExecutor,TimeoutError
            pool=ThreadPoolExecutor(max_workers=min(4,len(selected.domains)))
            futures={domain:pool.submit(collect,domain) for domain in selected.domains}
            try:
                for domain in selected.domains:
                    try:
                        results,event=futures[domain].result(timeout=max(.001,budget.remaining()))
                    except TimeoutError:
                        futures[domain].cancel()
                        results=[ToolResult(name='deadline',domain=domain,status='limited',message='Evidence collection deadline reached')]
                        event=ExecutionEvent(domain=domain,action='evidence collection',status='limited',elapsed_ms=0)
                    state.results.extend(results);state.events.append(event)
            finally:
                pool.shutdown(wait=False,cancel_futures=True)
        else:
            for domain in selected.domains:
                results,event=collect(domain)
                state.results.extend(results);state.events.append(event)
        def analyze():
            for domain in selected.domains:
                domain_results=[r for r in state.results if r.domain==domain]
                before=len(domain_results)
                started_domain=monotonic()
                analyst,_=investigate(engine,state,registries[domain],budget,domain,domain_results)
                state.results.extend(domain_results[before:])
                state.analysts.append(analyst)
                state.events.append(ExecutionEvent(domain=domain,action='specialist interpretation',
                    status=analyst.status,elapsed_ms=round((monotonic()-started_domain)*1000,2)))
            state.evidence=evidence_for(state.results)
            state.report=synthesize(engine,state,budget)
        if provider.enabled():
            key=cache.key_for(state)
            try:
                with cache.singleflight(engine,key) as connection:
                    if connection is None:
                        state.warnings.append('Equivalent research is in progress; retry to use its cache')
                    else:
                        cached=cache.read(connection,key)
                        if cached:
                            state.analysts=[AnalystResult.model_validate(a) for a in cached['analysts']]
                            state.results=[ToolResult.model_validate(r) for r in cached['results']]
                            state.report={**cached['report'],'analysis_cutoff':state.analysis_cutoff.isoformat()}
                            state.cache_hit=True
                        else:
                            analyze()
                            cache.write(connection,key,state)
            except Exception as exc:
                state.warnings.append('Research cache or execution unavailable ('+type(exc).__name__+')')
        else:
            analyze()
        state.evidence=evidence_for(state.results)
        state.generation_mode='groq_selected_server_rendered' if any(
            f.origin=='groq' for a in state.analysts for f in a.findings) else 'deterministic_fallback'
        state.usage = budget.usage.model_copy(deep=True)
        statuses = [result.status for result in state.results]
        state.status = 'completed' if all(s=='ok' for s in statuses) else 'partial' if 'ok' in statuses else 'unavailable'
        if any(a.status!='completed' for a in state.analysts) and state.status=='completed':
            state.status='partial'
        if not state.analysts:
            state.status='unavailable'
        state.warnings.extend([
            'Model-selected findings are predicate-validated and server-rendered; rejected claims are never displayed.',
            'Price history uses current stored revisions. Historical research excludes current valuations; current research uses only cached snapshots dated by the captured cutoff.',
            'Deadline checks are cooperative between reads; running database calls are not forcibly interrupted.',
        ])
    state.elapsed_ms = round((monotonic()-started)*1000,2)
    return state
