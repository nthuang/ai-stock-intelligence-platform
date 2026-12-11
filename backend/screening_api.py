"""Small deterministic screening endpoints; same offline/public rate controls."""
from threading import BoundedSemaphore
from fastapi import APIRouter,HTTPException
from backend import screening

router=APIRouter(prefix='/screening',tags=['Stock screening'])
slots=BoundedSemaphore(2)


@router.get('/metrics')
def metrics():
    return {'version':screening.VERSION,'metrics':screening.METRICS,
            'operators':['gt','gte','lt','lte','eq','between'],'missing':'Unavailable filter values never pass.'}


@router.get('/presets')
def presets():return {'presets':screening.presets()}


@router.get('/universes')
def universes():
    from backend.main import engine
    return screening.universes(engine)


def execute(function,request):
    from backend.main import engine
    if not slots.acquire(blocking=False):raise HTTPException(429,'Screening capacity reached; retry shortly')
    try:return function(engine,request)
    except ValueError as exc:raise HTTPException(422,str(exc)) from None
    except TimeoutError as exc:raise HTTPException(503,str(exc)) from None
    finally:slots.release()


@router.post('/search')
def search(request:screening.ScreenRequest):return execute(screening.search,request)


@router.post('/history')
def history(request:screening.HistoryRequest):return execute(screening.history,request)
