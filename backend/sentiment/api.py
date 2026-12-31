"""Provider-free stored sentiment queries; inference is an explicit offline job."""
from datetime import datetime,timedelta,timezone
import os
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,ConfigDict,Field,field_validator
from backend.sentiment import service
from backend.sentiment.inference import MODEL_VERSION,MANIFEST

router=APIRouter(prefix='/sentiment',tags=['Financial sentiment'])


from backend.market_history import MarketMode, policy


class SentimentQuery(BaseModel):
    market_mode:MarketMode='retrospective'
    model_config=ConfigDict(extra='forbid')
    companies:list[str]=Field(min_length=1,max_length=4)
    start:datetime|None=None
    cutoff:datetime|None=None
    strict:bool=True
    rolling:int=Field(default=7,ge=1,le=30)
    synthetic:bool=False
    @field_validator('start','cutoff')
    @classmethod
    def aware(cls,value):
        if value and (value.tzinfo is None or value>datetime.now(timezone.utc)):raise ValueError('Aware nonfuture timestamps required')
        return value


def query(engine,request):
    from backend.universe import names
    cutoff=request.cutoff or datetime.now(timezone.utc);start=request.start or cutoff-timedelta(days=30)
    if request.synthetic:
        if os.getenv('DATA_MODE')!='demo' or request.companies!=['DEMO']:raise ValueError('Synthetic sentiment requires DEMO alone in offline mode')
    elif not set(request.companies)<=set(names(engine)):raise ValueError('Select up to four monitored equities')
    if len(set(request.companies))!=len(request.companies):raise ValueError('Duplicate companies')
    result=service.report(engine,request.companies,start=start,cutoff=cutoff,strict=request.strict,rolling=request.rolling,synthetic=request.synthetic)
    result['market_policy']=policy(request.market_mode,cutoff)
    if result.get('articles'):
        prices=service.price_context(engine,market_mode=request.market_mode,tickers=request.companies,start=start,cutoff=cutoff,synthetic=request.synthetic)
        for company in result['companies']:company['stored_close_context']=prices[company['ticker']]
        result['limitations'].append(result['market_policy']['notice']+' Gaps are not filled; aligned charts are descriptive, not causation or predictive evidence.')
    return result


@router.get('/readiness')
def readiness():
    directory=os.getenv('SENTIMENT_MODEL_DIRECTORY','')
    from pathlib import Path
    present=bool(directory) and all((Path(directory)/name).is_file() and (Path(directory)/name).stat().st_size==spec['bytes'] for name,spec in MANIFEST['artifacts'].items())
    return {'model_version':MODEL_VERSION,'assets_present':present,'inference':'Explicit CLI only; APIs read stored classifications.',
        'limitation':MANIFEST['limitation'],'hash_verification':'Explicit setup required; file presence is not hash acceptance.'}


@router.post('/history')
def history(request:SentimentQuery):
    from backend.main import engine
    try:return query(engine,request)
    except ValueError as exc:raise HTTPException(422,str(exc)) from None
