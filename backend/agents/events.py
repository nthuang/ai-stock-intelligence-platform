"""Allowlisted observable node events; no prompts, tool payloads or model reasoning."""
from functools import wraps
from time import monotonic
from langgraph.config import get_stream_writer
from backend.operations import record


class ExecutionInterrupted(RuntimeError):
    pass


def observed(name,function):
    @wraps(function)
    def node(state,runtime):
        context=runtime.context
        if context.cancel is not None and context.cancel.is_set():
            raise ExecutionInterrupted('Research interrupted at a graph boundary')
        writer=get_stream_writer()
        domain=name.split('_')[0] if name.endswith(('_evidence','_analyst')) else None
        started=monotonic()
        def emit(phase,**fields):
            usage=context.budget.usage.model_dump() if context.budget else {}
            writer({'event':phase,'node':name,'domain':domain,'usage':usage,
                    'elapsed_ms':round((monotonic()-context.started)*1000,2),**fields})
            record('research_'+phase)
        emit('node_started')
        try:
            # All registered node functions accept the runtime argument.
            result=function(state,runtime)
        except Exception:
            emit('node_failed',status='failed')
            raise
        fields={'status':'completed','duration_ms':round((monotonic()-started)*1000,2)}
        if name=='supervisor':fields['domains']=result['report_state']['plan']['domains']
        if name=='cache_lookup':fields['cache_status']=result['cache_status']
        if name.endswith('_evidence'):
            fields['status']=result['collection_events'][domain]['status']
            filing=[r for r in result['collected'][domain] if r['name'].startswith('filing_')]
            if filing:emit('filing_retrieval_completed',status=filing[-1]['status'],
                passage_count=sum(len(data.get('passages',[])) for data in filing[-1]['data'].values()))
        if name.endswith('_analyst'):
            analyst=result['report_state']['analysts'][-1]
            fields['status']=analyst['status']
            emit('validation_completed',accepted_findings=len(analyst['findings']))
        emit('node_completed',**fields)
        return result
    return node
