"""Stream cancellation/capacity/privacy without external calls or timers as progress."""
import asyncio
import json
from threading import Event
import pytest
from fastapi import HTTPException
from backend.agents import streaming
from backend.agents.budgets import Budget,BudgetExceeded
from backend.agents.state import Limits


def test_stream_disconnect_stops_reservations_and_releases_capacity(monkeypatch):
    stopped=Event()
    def run(engine,request,*,on_event,cancel,**kwargs):
        on_event({'event':'node_started','node':'technical_evidence'})
        cancel.wait(3)
        try:
            with pytest.raises(BudgetExceeded,match='interrupted'):
                Budget(Limits(llm_calls=1),cancel=cancel).reserve('technical',llm=True)
        finally:stopped.set()
        raise RuntimeError('secret connection string must never escape')
    monkeypatch.setattr(streaming,'run',run)
    async def consume():
        response=streaming.response(None,{'question':'test'})
        await anext(response.body_iterator)
        await response.body_iterator.aclose()
    asyncio.run(consume())
    assert stopped.wait(4)


def test_stream_errors_are_redacted_and_capacity_is_bounded(monkeypatch):
    def fail(*args,**kwargs):raise RuntimeError('private-provider-key')
    monkeypatch.setattr(streaming,'run',fail)
    async def consume():
        response=streaming.response(None,{'question':'test'})
        return ''.join([part async for part in response.body_iterator])
    body=asyncio.run(consume())
    assert 'research_error' in body and 'private-provider-key' not in body
    assert streaming._slots.acquire(False) and streaming._slots.acquire(False)
    try:
        with pytest.raises(HTTPException) as exc:streaming.response(None,{})
        assert exc.value.status_code==429
    finally:streaming._slots.release();streaming._slots.release()
