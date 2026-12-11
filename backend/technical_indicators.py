"""Additional causal daily-bar indicators; existing RSI/EMA/ATR/ADX stay authoritative."""
import numpy as np
import pandas as pd
from pydantic import BaseModel,ConfigDict,Field

VERSION='daily-technical-extended-v1'


class Parameters(BaseModel):
    model_config=ConfigDict(extra='forbid')
    stochastic: int=Field(default=14,ge=5,le=63)
    stochastic_d: int=Field(default=3,ge=2,le=10)
    cci: int=Field(default=20,ge=5,le=63)
    williams: int=Field(default=14,ge=5,le=63)
    roc: int=Field(default=12,ge=1,le=63)
    money_flow: int=Field(default=20,ge=5,le=63)


FORMULAS={
 'stochastic_k':'100*(close-lowest low(n))/(highest high(n)-lowest low(n)); fast %K',
 'stochastic_d':'Simple moving average of fast %K over d sessions',
 'cci':'(typical price-SMA(typical price,n))/(0.015*mean absolute deviation in the SAME window)',
 'williams_r':'-100*(highest high(n)-close)/(highest high(n)-lowest low(n))',
 'roc_pct':'100*(close/close[n sessions ago]-1); requires n+1 contiguous valid closes',
 'vpt':'Cumulative volume*(close/previous close-1); zero seed/reset after a gap',
 'adl':'Cumulative ((2*close-high-low)/(high-low))*volume; zero-range bar contributes zero',
 'cmf':'Rolling sum(money-flow volume,n)/sum(volume,n); zero volume denominator is unavailable',
 'relative_volume':'Current volume / mean of PRIOR 20 valid sessions, excluding current session',
 'volume_confirmation':'Sign of close change when relative volume>=1.5; otherwise 0; not capital inflow/outflow',
 'sma_20_slope_pct':'100*(SMA20/SMA20 five sessions ago-1)',
 'ma_alignment':'1 if SMA20>SMA50>SMA200; -1 if reversed; 0 mixed; unavailable without all averages',
 'trend_consistency':'Absolute mean(sign(close change)) over 10 consecutive changes, range 0..1; no forecast',
 'normalized_atr_pct':'100*ATR14/close',
 'atr_lower':'close-ATR14; descriptive reference range, not a forecast or guaranteed bound',
 'atr_upper':'close+ATR14; descriptive reference range, not a forecast or guaranteed bound',
 'bb_width_pct':'100*(upper Bollinger band-lower band)/SMA20',
 'volatility_contraction':'Band width below .75*median of prior 20 widths (current excluded)',
 'volatility_expansion':'Band width above 1.25*median of prior 20 widths (current excluded)',
 'historical_volatility_pct':'Sample standard deviation of 20 daily log returns * sqrt(252)*100',
 'volatility_regime':'-1 below prior 126 volatility observations 25th percentile; 1 above 75th; otherwise 0',
 'distance_high_52w_pct':'100*(close/highest high of 252 sessions-1)',
 'distance_low_52w_pct':'100*(close/lowest low of 252 sessions-1)'}


def extend(out,parameters=None):
    p=Parameters.model_validate(parameters or {})
    c,h,l,v=out.close,out.high,out.low,out.volume
    span=h.rolling(p.stochastic).max()-l.rolling(p.stochastic).min()
    out['stochastic_k']=100*(c-l.rolling(p.stochastic).min())/span.replace(0,np.nan)
    out['stochastic_d']=out.stochastic_k.rolling(p.stochastic_d).mean()
    typical=(h+l+c)/3
    deviation=typical.rolling(p.cci).apply(lambda values:np.mean(np.abs(values-np.mean(values))),raw=True)
    out['cci']=(typical-typical.rolling(p.cci).mean())/(.015*deviation.replace(0,np.nan))
    width=h.rolling(p.williams).max()-l.rolling(p.williams).min()
    out['williams_r']=-100*(h.rolling(p.williams).max()-c)/width.replace(0,np.nan)
    out['roc_pct']=(c/c.shift(p.roc)-1)*100
    out.loc[c.rolling(p.roc+1).count()<p.roc+1,'roc_pct']=np.nan
    multiplier=(2*c-h-l)/(h-l).replace(0,np.nan)
    multiplier=multiplier.mask((h==l)&c.notna(),0)
    flow=multiplier*v
    def cumulative(values,zero_seed=False):
        accumulated=None;result=[]
        for valid,value in zip(c.notna(),values):
            if not valid:accumulated=None;result.append(np.nan);continue
            if accumulated is None:accumulated=0. if zero_seed else float(value)
            elif np.isfinite(value):accumulated+=float(value)
            else:accumulated=0. if zero_seed else float(value)
            result.append(accumulated)
        return result
    out['vpt']=cumulative(v*(c/c.shift()-1),True)
    out['adl']=cumulative(flow)
    out['cmf']=flow.rolling(p.money_flow).sum()/v.rolling(p.money_flow).sum().replace(0,np.nan)
    out['relative_volume']=v/v.shift().rolling(20).mean().replace(0,np.nan)
    out['volume_confirmation']=np.sign(c.diff()).where(out.relative_volume>=1.5,0).where(out.relative_volume.notna()&c.diff().notna())
    out['sma_20_slope_pct']=(out.sma_20/out.sma_20.shift(5)-1)*100
    available=out[['sma_20','sma_50','sma_200']].notna().all(axis=1)
    out['ma_alignment']=pd.Series(np.select([(out.sma_20>out.sma_50)&(out.sma_50>out.sma_200),
        (out.sma_20<out.sma_50)&(out.sma_50<out.sma_200)],[1.,-1.],default=0.),index=out.index).where(available)
    out['trend_consistency']=np.sign(c.diff()).rolling(10).mean().abs()
    out['normalized_atr_pct']=100*out.atr_14/c
    out['atr_lower']=c-out.atr_14;out['atr_upper']=c+out.atr_14
    out['bb_width_pct']=100*(out.bb_upper-out.bb_lower)/out.bb_middle.replace(0,np.nan)
    previous_width=out.bb_width_pct.shift().rolling(20).median()
    out['volatility_contraction']=(out.bb_width_pct<.75*previous_width).astype(float).where(previous_width.notna()&out.bb_width_pct.notna())
    out['volatility_expansion']=(out.bb_width_pct>1.25*previous_width).astype(float).where(previous_width.notna()&out.bb_width_pct.notna())
    out['historical_volatility_pct']=np.log(c/c.shift()).rolling(20).std(ddof=1)*np.sqrt(252)*100
    distribution=out.historical_volatility_pct.shift().rolling(126)
    low,high=distribution.quantile(.25),distribution.quantile(.75)
    out['volatility_regime']=pd.Series(np.select([out.historical_volatility_pct<low,out.historical_volatility_pct>high],[-1.,1.],default=0.),index=out.index).where(low.notna()&out.historical_volatility_pct.notna())
    out['distance_high_52w_pct']=100*(c/out.high_52w-1)
    out['distance_low_52w_pct']=100*(c/out.low_52w-1)
    return out
