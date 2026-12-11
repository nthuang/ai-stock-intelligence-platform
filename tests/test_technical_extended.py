import numpy as np
import pandas as pd
import pytest
from backend.technical import calculate
from tests.test_technical import candles


def test_momentum_formulas_warmups_and_flat_ranges():
    frame=candles();out=calculate(frame)
    assert out.stochastic_k.iloc[:13].isna().all()
    assert out.stochastic_d.iloc[:15].isna().all()
    assert out.stochastic_k.iloc[13]==pytest.approx(100*15/17)
    assert out.williams_r.iloc[13]==pytest.approx(out.stochastic_k.iloc[13]-100)
    assert out.roc_pct.iloc[12]==pytest.approx(12)
    typical=(frame.high+frame.low+frame.close)/3
    window=typical.iloc[:20]
    assert out.cci.iloc[19]==pytest.approx((window.iloc[-1]-window.mean())/(.015*np.abs(window-window.mean()).mean()))
    flat=frame.copy();flat[['open','high','low','close']]=100
    result=calculate(flat)
    assert result.cci.isna().all() and result.stochastic_k.isna().all() and result.williams_r.isna().all()


def test_volume_and_volatility_reference_and_gap_reset():
    frame=candles();frame['close']=frame.high;frame['open']=frame.close
    out=calculate(frame)
    assert out.adl.iloc[19]==20000 and out.cmf.iloc[19]==1
    assert out.relative_volume.iloc[20]==1
    expected=sum(1000*(frame.close.iloc[i]/frame.close.iloc[i-1]-1) for i in range(1,21))
    assert out.vpt.iloc[20]==pytest.approx(expected)
    assert out.normalized_atr_pct.iloc[-1]==pytest.approx(100*out.atr_14.iloc[-1]/out.close.iloc[-1])
    assert out.ma_alignment.iloc[-1]==1 and out.trend_consistency.iloc[-1]==1
    frame.iloc[40]=np.nan;out=calculate(frame)
    assert np.isnan(out.vpt.iloc[40]) and out.vpt.iloc[41]==0
    assert out.cmf.iloc[40:60].isna().all()
    assert out.roc_pct.iloc[40:53].isna().all()
    zero=candles();zero.volume=0
    assert calculate(zero).cmf.isna().all() and calculate(zero).relative_volume.isna().all()


def test_extended_indicators_prefix_invariance_and_parameter_validation():
    frame=candles();full=calculate(frame)
    for length in (25,100,230):pd.testing.assert_frame_equal(full.iloc[:length],calculate(frame.iloc[:length]))
    assert calculate(frame,{'stochastic':5}).stochastic_k.first_valid_index()==frame.index[4]
    with pytest.raises(ValueError):calculate(frame,{'roc':0})
    assert not np.isinf(full.select_dtypes(include='number').to_numpy()).any()
