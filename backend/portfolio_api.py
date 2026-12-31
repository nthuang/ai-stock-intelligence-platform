"""Single-owner private endpoints. Public fixtures never query the private engine."""
from backend.market_history import MarketMode
from datetime import datetime,timezone
from decimal import Decimal
import hmac,os
from uuid import UUID
from fastapi import APIRouter,Depends,Header,HTTPException,Query
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from backend import portfolio
from backend.models import Portfolio

router=APIRouter(tags=['Private portfolio'])


def authorize(x_portfolio_key:str=Header(default='')):
    configured=os.getenv('PORTFOLIO_API_KEY','')
    if os.getenv('DEPLOYMENT_MODE','local')=='public_demo' or not configured or not hmac.compare_digest(configured.encode(),x_portfolio_key.encode()):
        raise HTTPException(403,'Private portfolio access denied')
    return portfolio.OWNER


def encode(value):return jsonable_encoder(value,custom_encoder={Decimal:str})


def invoke(function,*args,**kwargs):
    from backend.main import engine
    try:return encode(function(engine,*args,**kwargs))
    except LookupError:raise HTTPException(404,'Portfolio not found') from None
    except ValueError as exc:raise HTTPException(422,str(exc)) from None
    except TimeoutError:raise HTTPException(503,'Portfolio analysis deadline reached') from None


@router.get('/portfolios')
def list_portfolios(owner=Depends(authorize),offset:int=Query(0,ge=0,le=20),limit:int=Query(20,ge=1,le=20)):
    from backend.main import engine
    with engine.connect() as connection:
        rows=connection.execute(select(Portfolio.__table__).where(Portfolio.owner_id==owner).order_by(Portfolio.created_at,Portfolio.id).offset(offset).limit(limit)).mappings().all()
    return encode({'portfolios':[dict(r) for r in rows],'identity_model':'One configured local owner, not multi-tenant authentication.'})


@router.post('/portfolios')
def create_portfolio(request:portfolio.CreatePortfolio,owner=Depends(authorize)):return invoke(portfolio.create,request,owner=owner)


@router.get('/portfolios/{portfolio_id}')
@router.get('/portfolios/{portfolio_id}/holdings')
def holdings(portfolio_id:UUID,cutoff:datetime|None=None,market_mode:MarketMode='retrospective',owner=Depends(authorize)):
    return invoke(portfolio.snapshot,str(portfolio_id),cutoff=cutoff,market_mode=market_mode,owner=owner)


@router.get('/portfolios/{portfolio_id}/transactions')
def transactions(portfolio_id:UUID,cutoff:datetime|None=None,owner=Depends(authorize),offset:int=Query(0,ge=0,le=2000),limit:int=Query(50,ge=1,le=100)):
    from backend.main import engine
    with engine.connect() as connection:
        if cutoff and (cutoff.tzinfo is None or cutoff>datetime.now(timezone.utc)):raise HTTPException(422,'Aware nonfuture cutoff required')
        try:portfolio.get(connection,portfolio_id,owner);rows=portfolio.transactions(connection,portfolio_id,cutoff)
        except LookupError:raise HTTPException(404,'Portfolio not found') from None
        except ValueError as exc:raise HTTPException(422,str(exc)) from None
    return encode({'transactions':rows[offset:offset+limit],'total':len(rows),'immutable':True})


@router.post('/portfolios/{portfolio_id}/transactions')
def append(portfolio_id:UUID,request:portfolio.Transaction,owner=Depends(authorize)):
    return invoke(portfolio.append,str(portfolio_id),request,owner=owner)


@router.post('/portfolios/{portfolio_id}/preview')
def preview(portfolio_id:UUID,request:portfolio.Transaction,owner=Depends(authorize)):
    return invoke(portfolio.append,str(portfolio_id),request,owner=owner,preview=True)


@router.get('/portfolio-demo')
def public_fixture(cutoff:datetime|None=None):
    if os.getenv('DATA_MODE')!='demo':raise HTTPException(404,'Offline fixture unavailable')
    from backend.portfolio_demo import snapshot
    try:return encode(snapshot(cutoff))
    except ValueError as exc:raise HTTPException(422,str(exc)) from None


@router.get('/portfolios/{portfolio_id}/performance')
@router.get('/portfolios/{portfolio_id}/risk')
def performance(portfolio_id:UUID,cutoff:datetime|None=None,market_mode:MarketMode='retrospective',start:datetime|None=None,window:int=Query(60,ge=20,le=126),benchmark:str=Query('SPY',pattern='^(SPY|QQQ)$'),owner=Depends(authorize)):
    from backend.portfolio_performance import report
    return invoke(report,str(portfolio_id),cutoff=cutoff,market_mode=market_mode,start=start,window=window,benchmark=benchmark,owner=owner)


@router.get('/portfolios/{portfolio_id}/allocation')
def allocation(portfolio_id:UUID,cutoff:datetime|None=None,market_mode:MarketMode='retrospective',window:int=Query(60,ge=20,le=126),owner=Depends(authorize)):
    from backend.portfolio_allocation import report
    return invoke(report,str(portfolio_id),cutoff=cutoff,market_mode=market_mode,window=window,owner=owner)


from backend.portfolio_allocation import Targets
from pydantic import BaseModel,ConfigDict,Field,field_validator


class PortfolioResearch(BaseModel):
    market_mode:MarketMode='retrospective'
    model_config=ConfigDict(extra='forbid')
    question:str=Field(default='Analyze portfolio historical performance, risk and concentration',min_length=1,max_length=1000)
    cutoff:datetime|None=None
    @field_validator('question')
    @classmethod
    def nonblank(cls,value):
        if not value.strip():raise ValueError('Question cannot be blank')
        return value.strip()
    @field_validator('cutoff')
    @classmethod
    def aware(cls,value):
        if value and (value.tzinfo is None or value>datetime.now(timezone.utc)):raise ValueError('Aware nonfuture cutoff required')
        return value

@router.post('/portfolios/{portfolio_id}/allocation')
def target_difference(portfolio_id:UUID,request:Targets,cutoff:datetime|None=None,market_mode:MarketMode='retrospective',owner=Depends(authorize)):
    from backend.portfolio_allocation import report
    return invoke(report,str(portfolio_id),cutoff=cutoff,market_mode=market_mode,owner=owner,targets=request)


@router.post('/portfolios/{portfolio_id}/research')
def research(portfolio_id:UUID,request:PortfolioResearch,owner=Depends(authorize)):
    from backend.portfolio_research import run
    result=invoke(run,str(portfolio_id),request.question,cutoff=request.cutoff,market_mode=request.market_mode,owner=owner)
    return result


@router.post('/portfolios/{portfolio_id}/research/stream')
def research_stream(portfolio_id:UUID,request:PortfolioResearch,owner=Depends(authorize)):
    from backend.main import engine
    from backend.agents.streaming import response
    from backend.agents.state import ResearchRequest
    from backend.portfolio_research import run
    # Resolve ownership before returning a stream; no private identifier comes
    # from model output or arbitrary runtime context in the HTTP request.
    with engine.connect() as connection:
        try:portfolio.get(connection,portfolio_id,owner)
        except LookupError:raise HTTPException(404,'Portfolio not found') from None
    def runner(database,validated,**kwargs):return run(database,str(portfolio_id),validated.question,cutoff=validated.cutoff,market_mode=validated.market_mode,owner=owner,**kwargs)
    return response(engine,ResearchRequest(question=request.question,market_mode=request.market_mode,cutoff=request.cutoff,domains=['risk']),runner=runner)


@router.post('/portfolio-demo/research/stream')
def demo_research_stream(request:PortfolioResearch):
    if os.getenv('DATA_MODE')!='demo':raise HTTPException(404,'Offline fixture unavailable')
    from backend.agents.streaming import response
    from backend.agents.state import ResearchRequest
    from backend.portfolio_demo import database,ID,OWNER
    from backend.portfolio_research import run
    cutoff=min(request.cutoff or datetime.now(timezone.utc),datetime(2026,6,30,23,59,tzinfo=timezone.utc))
    def runner(unused,validated,**kwargs):
        engine=database()
        try:return run(engine,ID,validated.question,cutoff=validated.cutoff,market_mode=validated.market_mode,owner=OWNER,synthetic=True,**kwargs)
        finally:engine.dispose()
    return response(None,ResearchRequest(question=request.question,market_mode=request.market_mode,cutoff=cutoff,domains=['risk']),runner=runner)
