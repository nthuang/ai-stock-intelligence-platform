"""Checkpoint-2 deterministic workflow. No model calls or provider refresh paths."""
from datetime import datetime, timezone
import re
from time import monotonic

from fastapi.encoders import jsonable_encoder
from backend.agents.state import ResearchRequest, ResearchState, Limits, ExecutionEvent, ToolResult
from backend.agents.supervisor import plan
from backend.agents.tools import ToolRegistry
from backend.agents.budgets import Budget
from backend.question_routing import answer


def run(engine, request, *, limits=None):
    # Revalidate even model inputs: do not trust model_copy/model_construct bypasses.
    request = ResearchRequest.model_validate(request.model_dump() if isinstance(request,ResearchRequest) else request)
    limits = Limits.model_validate(limits.model_dump() if isinstance(limits,Limits) else limits or {})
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
        registry = ToolRegistry(engine,state,budget)
        for domain in selected.domains:
            domain_started = monotonic()
            if domain == 'news':
                state.results.append(ToolResult(name='news',domain=domain,status='unavailable',
                    message='News workflow awaits shared provider-budget integration; use the existing /ask news path.'))
            else:
                name = {'technical':'technical_summary','fundamental':'fundamental_summary','risk':'risk_metrics'}[domain]
                result = registry.execute(domain,{'name':name,'companies':selected.companies})
                state.results.append(result)
                # Conditional follow-up only for explicitly requested history and usable base data.
                if result.status == 'ok' and domain in ('technical','fundamental') and re.search(
                        r'history|historical|crossovers?|over time|statement trends',request.question,re.I):
                    state.results.append(registry.execute(domain,{'name':domain+'_history','companies':selected.companies}))
            state.events.append(ExecutionEvent(domain=domain,action='stored evidence collection',
                status=state.results[-1].status,elapsed_ms=round((monotonic()-domain_started)*1000,2)))
        state.usage = budget.usage.model_copy(deep=True)
        statuses = [result.status for result in state.results]
        state.status = 'completed' if all(s=='ok' for s in statuses) else 'partial' if 'ok' in statuses else 'unavailable'
        state.warnings.extend([
            'Deterministic evidence collection only; specialist interpretation and synthesis are not implemented yet.',
            'Price history uses current stored revisions; fixed-cutoff fundamentals exclude current Yahoo valuation snapshots.',
            'Deadline checks are cooperative between reads; running database calls are not forcibly interrupted.',
        ])
    state.elapsed_ms = round((monotonic()-started)*1000,2)
    return state
