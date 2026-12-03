"""Provider-free typed valuation endpoints; no persistence or external refresh."""
from datetime import datetime
from typing import Literal
from fastapi import APIRouter,HTTPException,Query
from backend import valuation,valuation_inputs,comparison
from backend.valuation_schemas import DCFRequest,ScenarioRequest,SensitivityRequest,ReverseRequest,MultipleRequest,DividendRequest,MarginRequest,ValuationResult

router=APIRouter(tags=['Valuation and comparison'])


@router.post('/valuation/dcf',response_model=ValuationResult)
def dcf(request:DCFRequest):return valuation.dcf(request)


@router.post('/valuation/scenarios')
def scenarios(request:ScenarioRequest):return valuation.scenarios(request)


@router.post('/valuation/sensitivity')
def sensitivity(request:SensitivityRequest):return valuation.sensitivity(request)


@router.post('/valuation/reverse-dcf',response_model=ValuationResult)
def reverse(request:ReverseRequest):return valuation.reverse_dcf(request)


@router.post('/valuation/multiples',response_model=ValuationResult)
def multiples(request:MultipleRequest):return valuation.multiple_valuation(request)


@router.post('/valuation/dividend-discount',response_model=ValuationResult)
def dividends(request:DividendRequest):return valuation.dividend_discount(request)


@router.post('/valuation/margin-of-safety',response_model=ValuationResult)
def margin(request:MarginRequest):return valuation.margin_of_safety(request)


@router.get('/valuation/{ticker}/inputs')
def inputs(ticker:str,period:Literal['annual','quarterly','ttm']='annual',cutoff:datetime|None=None,currency:str=Query(default='USD',pattern='^[A-Z]{3}$')):
    from backend.main import engine
    try:
        comparison.allowed(engine,[ticker])
        from datetime import timezone
        if cutoff and (cutoff.tzinfo is None or cutoff>datetime.now(timezone.utc)):raise ValueError('Invalid cutoff')
        return valuation_inputs.prepare(engine,ticker,period=period,cutoff=cutoff,currency=currency)
    except ValueError:raise HTTPException(422,detail='Invalid monitored ticker, currency or historical cutoff') from None


@router.post('/compare')
def compare(request:comparison.ComparisonRequest):
    from backend.main import engine
    try:return comparison.compare(engine,request)
    except ValueError:raise HTTPException(422,detail='Invalid comparison scope or analytical window') from None
