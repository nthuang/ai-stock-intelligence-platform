import numpy as np
import pandas as pd
import pytest
from backend.technical import calculate
from backend.market_structure import analyze


def path(prices):
    prices=np.asarray(prices,dtype=float)
    return pd.DataFrame({'open':prices,'high':prices+.2,'low':prices-.2,'close':prices,'volume':1000.},index=pd.bdate_range('2025-01-02',periods=len(prices)))


def test_pivots_require_right_window_and_no_future_confirmation():
    frame=calculate(path([90,95,100,95,90,85,90,95,100,95,90,80,78]))
    short=analyze(frame.iloc[:4]);assert not short['pivots']
    available=analyze(frame.iloc[:5]);high=available['pivots'][0]
    assert high['date']==frame.index[2].date().isoformat()
    assert high['confirmable_date']==frame.index[4].date().isoformat()
    early=analyze(frame.iloc[:10]);assert not any(p['kind']=='double_top' for p in early['patterns'])
    later=analyze(frame)
    pattern=next(p for p in later['patterns'] if p['kind']=='double_top')
    assert pattern['status']=='confirmed' and pattern['confirmation_date']>=pattern['candidate_date']
    assert all(p['confirmable_date']<=frame.index[-1].date().isoformat() for p in later['pivots'])


def test_double_bottom_candidate_confirmation_and_invalidation():
    prices=[110,105,100,105,110,115,110,105,100,105,110,120,121,95]
    candidate=analyze(calculate(path(prices[:11])))
    assert any(p['kind']=='double_bottom' and p['status']=='candidate' for p in candidate['patterns'])
    confirmed=analyze(calculate(path(prices[:13])))
    assert any(p['kind']=='double_bottom' and p['status']=='confirmed' for p in confirmed['patterns'])
    invalid=analyze(calculate(path(prices)))
    assert any(p['kind']=='double_bottom' and p['status']=='invalidated' for p in invalid['patterns'])


def test_no_patterns_for_monotonic_or_missing_windows():
    assert not analyze(calculate(path(range(100,160))))['patterns']
    frame=path([90,95,100,95,90,85,90,95,100,95,90,80,78]);frame.iloc[7:10]=np.nan
    assert not analyze(calculate(frame))['patterns']


def test_head_shoulders_and_inverse_geometry():
    close=[90,95,100,95,90,95,110,95,90,95,100,95,90,80,75]
    result=analyze(calculate(path(close)),{'pivot_window':1})
    assert any(p['kind']=='head_shoulders' and p['status']=='confirmed' for p in result['patterns'])
    inverse=[200-value for value in close]
    assert any(p['kind']=='inverse_head_shoulders' and p['status']=='confirmed' for p in analyze(calculate(path(inverse)),{'pivot_window':1})['patterns'])


@pytest.mark.parametrize('kind,highs,lows',[('ascending_triangle',[110,110,110],[90,95,100]),
    ('descending_triangle',[110,105,100],[90,90,90]),('symmetrical_triangle',[115,110,105],[85,90,95]),
    ('rectangle',[110,110,110],[100,100,100])])
def test_triangle_and_rectangle_candidates(kind,highs,lows):
    prices=[102]
    for high,low in zip(highs,lows):prices.extend([high,low])
    prices.append((highs[-1]+lows[-1])/2)
    result=analyze(calculate(path(prices)),{'pivot_window':1})
    assert any(p['kind']==kind for p in result['patterns'])


def test_candlestick_rules_and_confirmation_dates():
    frame=path([100,99,98,97,96])
    frame.iloc[-1]=[95,99,94,98,1000]
    frame.iloc[-2]=[98,98.2,95.8,96,1000]
    result=analyze(calculate(frame))
    engulf=next(p for p in result['candlesticks'] if p['kind']=='bullish_engulfing')
    assert engulf['confirmation_date']==frame.index[-1].date().isoformat()
    flat=path([100]*20)
    assert any(p['kind']=='doji' for p in analyze(calculate(flat))['candlesticks'])


def test_breakouts_use_prior_range_not_current_high():
    frame=path([100+np.sin(i) for i in range(30)]+[110,102])
    result=analyze(calculate(frame))
    assert any(e['kind']=='breakout' for e in result['events'])
    assert any(e['kind']=='retest' for e in result['events'])
    failed=path([100+np.sin(i) for i in range(30)]+[110,101])
    assert not any(e['kind']=='retest' for e in analyze(calculate(failed))['events'])
