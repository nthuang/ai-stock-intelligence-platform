"""Deterministic annual, end-of-year valuation models; no providers or framework state."""
import math
from pydantic import ValidationError
from backend.valuation_schemas import (
    DCFRequest, ScenarioRequest, SensitivityRequest, ReverseRequest, MultipleRequest,
    DividendRequest, MarginRequest, ValuationResult,
)

VERSION = 'valuation-v1'
WARNING = 'Hypothetical valuation conditional on explicit assumptions; not a forecast, consensus estimate or trading recommendation.'


def result(request, values=None, *, forecast=None, warnings=None, reason=None):
    values=values or {}
    def finite(value):
        if isinstance(value,dict):return all(finite(v) for v in value.values())
        if isinstance(value,list):return all(finite(v) for v in value)
        return not isinstance(value,(float,int)) or (math.isfinite(value) and abs(value)<=1e100)
    if not finite([values,forecast or []]):
        values={};forecast=[];reason='Calculation exceeded the finite numerical safety range'
    return ValuationResult(status='unavailable' if reason else 'ok',methodology_version=VERSION,
        assumptions=request.model_dump(mode='json'),values=values,forecast=forecast or [],
        warnings=[WARNING,*(warnings or [])],reason=reason)


def bridge_equity(enterprise_value, bridge):
    return enterprise_value + bridge.cash + bridge.nonoperating_assets - bridge.debt - bridge.other_claims


def price_comparison(value, request):
    ref=request.market_reference
    return {'value_per_share':value,'reference_price':ref.price if ref else None,
            'reference_as_of':ref.as_of.isoformat() if ref else None,
            'difference_from_reference_pct':100*(value/ref.price-1) if ref else None}


def dcf(request: DCFRequest) -> ValuationResult:
    request=DCFRequest.model_validate(request)
    cash=request.starting_cash_flow;rows=[]
    rates=request.growth_rates*request.horizon if len(request.growth_rates)==1 else request.growth_rates
    for year,growth in enumerate(rates,1):
        cash*=1+growth
        factor=(1+request.discount_rate)**year
        rows.append({'year':year,'growth_rate':growth,'cash_flow':cash,'discount_factor':factor,'present_value':cash/factor})
    if cash<=0:
        return result(request,forecast=rows,reason='A nonpositive terminal cash flow cannot support this perpetual-growth model. Supply a defensible normalized positive base or use another model.')
    terminal_cash=cash*(1+request.terminal_growth)
    terminal=terminal_cash/(request.discount_rate-request.terminal_growth)
    terminal_pv=terminal/(1+request.discount_rate)**request.horizon
    cash_pv=math.fsum(row['present_value'] for row in rows)
    operating_value=cash_pv+terminal_pv
    equity=bridge_equity(operating_value,request.bridge) if request.method=='fcff' else operating_value
    share=equity/request.shares_outstanding
    fraction=terminal_pv/operating_value if operating_value>0 else None
    warnings=['Annual end-of-year cash flows; no mid-year convention, dilution forecast or automatic tax/leverage estimation.',
              'Cash flows, discount rates and terminal growth must use consistent nominal currency assumptions.']
    if fraction is not None and fraction>.75:warnings.append('More than 75% of the discounted operating/equity cash-flow value comes from terminal value; this is a disclosure threshold, not a quality score.')
    if equity<0:warnings.append('Negative modeled equity is retained, not floored to zero; this model does not capture limited-liability optionality or restructuring.')
    if request.market_reference and (request.valuation_date-request.market_reference.as_of).days>7:
        warnings.append('Reference price is more than seven days older than the valuation date.')
    return result(request,{'present_value_cash_flows':cash_pv,'terminal_cash_flow':terminal_cash,
        'terminal_value':terminal,'present_value_terminal':terminal_pv,'terminal_value_fraction':fraction,
        'enterprise_value':operating_value if request.method=='fcff' else None,'equity_value':equity,
        **price_comparison(share,request)},forecast=rows,warnings=warnings)


def scenarios(request: ScenarioRequest):
    return {'methodology_version':VERSION,'basis':'hypothetical','probabilities':None,
        'scenarios':{name:dcf(getattr(request,name)).model_dump(mode='json') for name in ('bear','base','bull')},
        'warnings':['Scenario names are user labels, not guaranteed valuation rankings or assigned probabilities.']}


def sensitivity(request: SensitivityRequest):
    matrix=[]
    for discount in request.discount_rates:
        row=[]
        for growth in request.growth_values:
            body=request.base.model_dump()
            body['discount_rate']=discount
            body['growth_rates' if request.axis=='forecast_growth' else 'terminal_growth']=[growth] if request.axis=='forecast_growth' else growth
            try:
                calc=dcf(DCFRequest.model_validate(body))
                row.append({'status':calc.status,'value_per_share':calc.values.get('value_per_share'),'reason':calc.reason})
            except ValidationError:
                row.append({'status':'invalid','value_per_share':None,'reason':'Incompatible discount/terminal growth assumptions'})
        matrix.append(row)
    return {'methodology_version':VERSION,'axis':request.axis,'growth_values':request.growth_values,
        'discount_rates':request.discount_rates,'matrix':matrix,'base':dcf(request.base).model_dump(mode='json'),
        'warnings':['Rows vary discount rate; columns vary growth. Forecast-growth cells replace the entire growth path with a constant rate.',
                    'Small changes near discount rate = terminal growth cause large valuation changes. These are hypothetical assumptions.']}


def reverse_dcf(request: ReverseRequest) -> ValuationResult:
    target=request.base.market_reference.price
    low,high=request.lower_growth,request.upper_growth
    def residual(growth):
        calc=dcf(DCFRequest.model_validate({**request.base.model_dump(),'growth_rates':[growth]}))
        value=calc.values.get('value_per_share')
        return value-target if calc.status=='ok' else None
    left,right=residual(low),residual(high)
    common={'reference_price':target,'search_interval':[low,high],'converged':False,'implied_growth':None,
            'residual_error':None,'iterations':0,'tolerance_price_units':request.tolerance}
    if left is None or right is None:
        return result(request,common,reason='Valuation unavailable at the search bounds')
    if left*right>0:
        return result(request,{**common,'boundary_residuals':[left,right]},reason='No root bracketed in the selected growth interval')
    candidate=low;error=left
    for iteration in range(request.max_iterations+1):
        if abs(left)<=request.tolerance:candidate,error=low,left
        elif abs(right)<=request.tolerance:candidate,error=high,right
        else:
            candidate=(low+high)/2;error=residual(candidate)
        if error is None:break
        if abs(error)<=request.tolerance:
            return result(request,{**common,'converged':True,'implied_growth':candidate,'residual_error':error,'iterations':iteration},
                          warnings=['Implied constant growth under this model only; not the market’s actual consensus forecast.'])
        if iteration==request.max_iterations:break
        if left*error<=0:high,right=candidate,error
        else:low,left=candidate,error
    return result(request,{**common,'residual_error':error,'iterations':request.max_iterations},reason='Root did not converge within the bounded iteration budget')


def multiple_valuation(request: MultipleRequest) -> ValuationResult:
    if request.metric_value<=0:return result(request,reason='Positive EPS or EBITDA is required for this positive-multiple model')
    product=request.metric_value*request.multiple
    if request.method=='pe':
        values={'enterprise_value':None,'equity_value':None,**price_comparison(product,request)}
    else:
        equity=bridge_equity(product,request.bridge)
        values={'enterprise_value':product,'equity_value':equity,**price_comparison(equity/request.shares_outstanding,request)}
    return result(request,values,warnings=['Selected multiple is an assumption, not a peer consensus. Industry, growth, leverage and accounting differences matter.',
        *(['Negative modeled equity; this model omits limited-liability optionality.'] if values.get('equity_value') is not None and values['equity_value']<0 else [])])


def dividend_discount(request: DividendRequest) -> ValuationResult:
    if request.annual_dividend_per_share==0:return result(request,reason='A zero current dividend does not support the stable-dividend model')
    dividend=request.annual_dividend_per_share*(1+request.dividend_growth)
    value=dividend/(request.cost_of_equity-request.dividend_growth)
    return result(request,{'next_annual_dividend':dividend,**price_comparison(value,request)},
        warnings=['Requires sustainable, stable per-share dividends growing perpetually. Unsuitable for nonpayers or unstable payout policies.'])


def margin_of_safety(request: MarginRequest) -> ValuationResult:
    value=request.intrinsic_value;price=request.market_price
    return result(request,{'threshold_price':value*(1-request.desired_discount),
        'desired_discount_pct':100*request.desired_discount,
        'market_discount_to_value_pct':100*(1-price/value) if price else None,
        'difference_from_market_pct':100*(value/price-1) if price else None},
        warnings=['Margin of safety uses intrinsic value as denominator; percentage upside uses market price. Both depend on the reliability of the valuation.'])
