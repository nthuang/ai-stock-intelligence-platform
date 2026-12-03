"""Explicit valuation assumptions. Rates are decimal fractions; money is unscaled."""
from datetime import date, datetime, timezone
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

Number = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=-1e24, le=1e24)]
Positive = Annotated[float, Field(strict=True, allow_inf_nan=False, gt=0, le=1e24)]
Nonnegative = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0, le=1e24)]
Growth = Annotated[float, Field(strict=True, allow_inf_nan=False, gt=-1, le=5)]
Rate = Annotated[float, Field(strict=True, allow_inf_nan=False, ge=0.000001, le=1)]
Currency = Annotated[str, Field(pattern=r'^[A-Z]{3}$')]


class Contract(BaseModel):
    model_config = ConfigDict(extra='forbid', validate_assignment=True)


class MarketReference(Contract):
    price: Positive
    currency: Currency
    as_of: datetime
    # Client-supplied prices are assumptions, never independently verified observations.
    basis: Literal['user_assumption', 'hypothetical'] = 'user_assumption'


class EquityBridge(Contract):
    cash: Nonnegative
    debt: Nonnegative
    nonoperating_assets: Nonnegative
    other_claims: Nonnegative


class ValuationContext(Contract):
    currency: Currency
    units: Literal['currency_units'] = 'currency_units'
    valuation_date: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    period_end: date
    basis: Literal['user_assumptions', 'hypothetical'] = 'user_assumptions'
    market_reference: MarketReference | None = None

    @model_validator(mode='after')
    def dates_and_currency(self):
        if self.valuation_date.tzinfo is None or self.valuation_date > datetime.now(timezone.utc):
            raise ValueError('Valuation date must be timezone-aware and not in the future')
        if self.period_end > self.valuation_date.date():
            raise ValueError('Financial period must end by the valuation date')
        ref = self.market_reference
        if ref and (ref.currency != self.currency or ref.as_of.tzinfo is None or ref.as_of > self.valuation_date):
            raise ValueError('Reference must have matching currency and a timezone-aware date by the valuation cutoff')
        return self


class DCFRequest(ValuationContext):
    method: Literal['fcff', 'fcfe']
    starting_cash_flow: Number
    horizon: int = Field(strict=True, ge=1, le=20)
    growth_rates: list[Growth] = Field(min_length=1, max_length=20)
    discount_rate: Rate
    discount_rate_kind: Literal['wacc', 'cost_of_equity']
    terminal_growth: Growth
    shares_outstanding: Positive
    bridge: EquityBridge | None = None

    @model_validator(mode='after')
    def methodology(self):
        if len(self.growth_rates) not in (1, self.horizon):
            raise ValueError('Supply one constant growth rate or exactly one rate per forecast year')
        if self.discount_rate <= self.terminal_growth:
            raise ValueError('Discount rate must exceed perpetual terminal growth')
        if self.method == 'fcff' and (self.discount_rate_kind != 'wacc' or self.bridge is None):
            raise ValueError('FCFF requires WACC and an explicit enterprise-to-equity bridge')
        if self.method == 'fcfe' and (self.discount_rate_kind != 'cost_of_equity' or self.bridge is not None):
            raise ValueError('FCFE requires cost of equity and no enterprise debt/cash bridge')
        return self


class ScenarioRequest(Contract):
    bear: DCFRequest
    base: DCFRequest
    bull: DCFRequest

    @model_validator(mode='after')
    def comparable(self):
        for scenario in (self.bear, self.bull):
            for key in ('currency', 'method', 'valuation_date', 'market_reference'):
                if getattr(scenario, key) != getattr(self.base, key):
                    raise ValueError('Scenarios must share currency, method, valuation date and market reference')
        return self


class SensitivityRequest(Contract):
    base: DCFRequest
    axis: Literal['forecast_growth', 'terminal_growth']
    growth_values: list[Growth] = Field(min_length=1, max_length=9)
    discount_rates: list[Rate] = Field(min_length=1, max_length=9)


class ReverseRequest(Contract):
    base: DCFRequest
    lower_growth: Growth = -0.5
    upper_growth: Growth = 1.0
    tolerance: Positive = 0.000001
    max_iterations: int = Field(strict=True, ge=1, le=200, default=100)

    @model_validator(mode='after')
    def interval(self):
        if self.lower_growth >= self.upper_growth or self.base.market_reference is None:
            raise ValueError('Reverse DCF needs an ordered search interval and a dated reference price')
        if len(self.base.growth_rates) != 1:
            raise ValueError('Reverse DCF solves a constant forecast growth rate only')
        return self


class MultipleRequest(ValuationContext):
    method: Literal['pe', 'ev_ebitda']
    metric_value: Number
    multiple: Positive
    shares_outstanding: Positive | None = None
    bridge: EquityBridge | None = None

    @model_validator(mode='after')
    def methodology(self):
        if self.method == 'pe' and (self.bridge is not None or self.shares_outstanding is not None):
            raise ValueError('P/E uses EPS per share, without an enterprise bridge or another share division')
        if self.method == 'ev_ebitda' and (self.bridge is None or self.shares_outstanding is None):
            raise ValueError('EV/EBITDA requires total EBITDA, an explicit bridge and shares')
        return self


class DividendRequest(ValuationContext):
    annual_dividend_per_share: Nonnegative
    dividend_growth: Growth
    cost_of_equity: Rate

    @model_validator(mode='after')
    def perpetual_growth(self):
        if self.cost_of_equity <= self.dividend_growth:
            raise ValueError('Cost of equity must exceed perpetual dividend growth')
        return self


class MarginRequest(Contract):
    intrinsic_value: Positive
    desired_discount: Annotated[float, Field(strict=True, ge=0, lt=1, allow_inf_nan=False)]
    market_price: Positive | None = None
    currency: Currency


class ValuationResult(Contract):
    status: Literal['ok', 'unavailable']
    methodology_version: str
    assumptions: dict
    values: dict = Field(default_factory=dict)
    forecast: list[dict] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    reason: str | None = None
