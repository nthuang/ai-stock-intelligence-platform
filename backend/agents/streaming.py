"""Bounded, connection-scoped SSE. Disconnect never triggers automatic replay."""
import asyncio
import json
from queue import Queue,Empty,Full
from threading import BoundedSemaphore,Event,Thread
from uuid import uuid4
from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from backend.agents.checkpointing import enabled,can_replay,execute
from backend.agents.graph import run
from backend.agents.events import ExecutionInterrupted

# At most two active stream workers per API process; no unbounded task/queue backlog.
_slots=BoundedSemaphore(2)


def response(engine,request=None,*,research_id=None,resume=False,runner=None):
    if runner is not None and resume:raise HTTPException(422,'Private snapshot streams are ephemeral')
    if resume and not can_replay():raise HTTPException(503,detail='Durable research is not enabled')
    if not _slots.acquire(blocking=False):raise HTTPException(429,detail='Research stream capacity reached')
    identifier=research_id or str(uuid4())
    queue=Queue(maxsize=128);cancel=Event();done=Event();durable=(can_replay() if resume else enabled()) and runner is None

    def send(event):
        if cancel.is_set():return
        try:queue.put_nowait(event)
        except Full:cancel.set()  # Slow reader: stop at the next safe boundary.

    def work():
        try:
            send({'event':'research_accepted','research_id':identifier,'durable':durable,'resume':resume})
            if resume:
                result=execute(engine,thread_id=identifier,resume=True,on_event=send,cancel=cancel)
            else:
                result=(runner or run)(engine,request,thread_id=identifier,on_event=send,cancel=cancel)
            send({'event':'research_interrupted' if result.lifecycle=='interrupted' else 'research_completed',
                  'research_id':identifier,'resumable':durable and result.lifecycle=='interrupted',
                  'report':result.model_dump(mode='json')})
        except ExecutionInterrupted:
            send({'event':'research_interrupted','research_id':identifier,'resumable':durable})
        except Exception:
            # Never send framework/provider exception strings or connection details.
            send({'event':'research_error','research_id':identifier,'resumable':durable,
                  'message':'Research execution stopped. A durable checkpoint may be recoverable.' if durable else 'Research execution stopped.'})
        finally:
            done.set();_slots.release()

    async def events():
        sequence=0
        worker=Thread(target=work,name='research-stream',daemon=True)
        worker.start()
        try:
            while not done.is_set() or not queue.empty():
                try:event=queue.get_nowait()
                except Empty:
                    await asyncio.sleep(.05)
                    continue
                sequence+=1
                yield f'id: {identifier}:{sequence}\nevent: {event["event"]}\ndata: {json.dumps(event,separators=(",",":"))}\n\n'
        finally:
            cancel.set()  # In-flight I/O may finish; subsequent provider reservations stop.
    return StreamingResponse(events(),media_type='text/event-stream',headers={
        'Cache-Control':'no-store','X-Accel-Buffering':'no','X-Research-ID':identifier})
