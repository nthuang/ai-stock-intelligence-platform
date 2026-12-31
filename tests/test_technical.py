from datetime import datetime, timezone
import json
import numpy as np
import pandas as pd
import pytest
from sqlalchemy import create_engine
from backend.technical import calculate, smooth, events, report
from backend.models import Base, StockPrice, PriceHistoryState


def candles(n=300):
    close = np.arange(n, dtype=float) + 100
    return pd.DataFrame({'open': close, 'high': close+2, 'low': close-2,
                         'close': close, 'volume': 1000.}, index=pd.bdate_range('2024-01-01', periods=n))


def test_sma_ema_bands_and_minimums():
    data = calculate(candles())
    assert data.sma_20.iloc[19] == 109.5
    assert np.isnan(data.sma_200.iloc[198])
    assert data.sma_200.iloc[199] == 199.5
    assert data.ema_12.iloc[11] == 105.5
    assert data.ema_12.iloc[12] == 106.5
    assert data.bb_upper.iloc[19] == pytest.approx(109.5 + 2*np.std(np.arange(20)))
    assert data.high_52w.iloc[251] == 353
    assert data.support_20.iloc[20] == 98
    assert data.resistance_20.iloc[20] == 121
    assert data.obv.iloc[-1] == 299000
    assert data.distance_sma_200_pct.iloc[-1] == pytest.approx((399/299.5-1)*100)


def test_wilder_seed_and_recurrence():
    result = smooth(pd.Series([1., 2., 3., 8., np.nan, 4., 5., 6.]), 3)
    assert result.iloc[2] == 2
    assert result.iloc[3] == 4
    assert result.iloc[4:7].isna().all()
    assert result.iloc[7] == 5


def test_rsi_atr_adx_and_macd():
    data = calculate(candles())
    assert data.rsi_14.iloc[:14].isna().all()
    assert data.rsi_14.iloc[14] == 100
    assert data.atr_14.iloc[14] == 4
    assert data.adx_14.iloc[:27].isna().all()
    assert data.adx_14.iloc[27] == 100
    assert data.macd.iloc[25] == pytest.approx(7)
    assert data.macd_signal.iloc[:33].isna().all()
    assert data.macd_signal.iloc[33] == pytest.approx(7)
    assert data.macd_histogram.iloc[33] == pytest.approx(0)


def test_invalid_and_flat_data():
    frame=candles(60);frame.loc[:, ['open','high','low','close']]=100.
    data=calculate(frame)
    assert data.rsi_14.isna().all() and data.adx_14.isna().all()
    assert data.atr_14.iloc[-1] == 0
    for column,value in [('close',0),('high',99),('volume',-1),('open',np.inf)]:
        broken=frame.copy();broken.iloc[30,broken.columns.get_loc(column)]=value
        result=calculate(broken)
        assert not result.valid.iloc[30]
        assert result.ema_12.iloc[30:42].isna().all()
        assert result.rsi_14.iloc[30:45].isna().all()
    frame.iloc[30]=np.nan
    assert calculate(frame).sma_20.iloc[30:50].isna().all()


def test_events_and_no_future_leakage():
    frame=candles();frame.loc[frame.index[220]:,'close']=np.linspace(320,150,80)
    frame['open']=frame.close;frame['high']=frame.close+2;frame['low']=frame.close-2
    full=calculate(frame);prefix=calculate(frame.iloc[:250])
    pd.testing.assert_frame_equal(full.iloc[:250],prefix)
    found=events(full)
    assert any(e['indicator']=='sma_20_50' and e['direction']=='below' for e in found)
    assert any(e['indicator']=='macd_signal' and e['direction']=='below' for e in found)
    assert any(e['indicator']=='rsi_30' and e['direction']=='below' for e in found)
    assert events(prefix)==[e for e in found if e['date']<=prefix.index[-1].date().isoformat()]


def test_report_calendar_cutoff_and_serialization():
    engine=create_engine('sqlite://');Base.metadata.create_all(engine)
    with engine.begin() as c:
        c.execute(StockPrice.__table__.insert(),[dict(ticker='AAPL',date=datetime(2026,1,d),open=100,high=102,low=99,close=101,volume=100) for d in (2,6,7)])
    result=report(engine,'AAPL',cutoff=datetime(2026,1,7,16,tzinfo=timezone.utc),now=datetime(2026,1,8,tzinfo=timezone.utc))
    assert [r['date'] for r in result['series']]==['2026-01-02','2026-01-05','2026-01-06']
    assert result['availability']['missing_or_invalid_sessions']==1
    assert result['latest']['session_status']=='unknown'
    json.dumps(result,allow_nan=False)
    assert report(engine,'UNKNOWN')['status']=='unavailable'


def test_incremental_history_and_split_reconciliation(monkeypatch):
    from scripts import fetch_data
    engine=create_engine('sqlite://');Base.metadata.create_all(engine)
    now=datetime.now(timezone.utc)
    with engine.begin() as c:
        c.execute(PriceHistoryState.__table__.insert(),dict(ticker='AAPL',backfilled_at=now,coverage_start=datetime(2026,1,2)))
        c.execute(StockPrice.__table__.insert(),[dict(ticker='AAPL',date=datetime(2026,1,d),open=100,high=102,low=99,close=101,volume=100) for d in (2,5,6)])
    monkeypatch.setattr(fetch_data,'engine',engine)
    calls=[]
    split=[False]
    def download(ticker,**kwargs):
        calls.append(kwargs)
        return pd.DataFrame({'Open':[100.,100.], 'High':[102.,102.], 'Low':[99.,99.], 'Close':[100. if split[0] else 101.,101.], 'Volume':[100.,100.], 'Stock Splits':[2. if split[0] else 0.,0.]},index=pd.DatetimeIndex(['2026-01-05','2026-01-06'],name='Date'))
    monkeypatch.setattr(fetch_data,'require_downloader',download)
    data=fetch_data.fetch_ticker_data('AAPL')
    assert 'start' in calls[0] and 'period' not in calls[0]
    assert len(data)==3 and 'Backfill At' not in data
    split[0]=True;calls.clear()
    data=fetch_data.fetch_ticker_data('AAPL')
    assert len(calls)==2 and calls[1]['period']=='2y'
    assert 'Backfill At' in data


def test_rsi_mixed_prices_reference_and_atr_gap():
    close=[44.34,44.09,44.15,43.61,44.33,44.83,45.10,45.42,45.84,46.08,45.89,46.03,45.61,46.28,46.28,46.00]
    frame=candles(len(close));frame['close']=close;frame['open']=close;frame['high']=frame.close+.1;frame['low']=frame.close-.1
    result=calculate(frame)
    assert result.rsi_14.iloc[14]==pytest.approx(70.464135,abs=1e-6)
    assert result.rsi_14.iloc[15]==pytest.approx(66.249619,abs=1e-6)
    frame=candles(16);frame.iloc[-1]=[150.,152.,148.,150.,1000.]
    result=calculate(frame)
    assert result.atr_14.iloc[-1]==pytest.approx((4*13+(152-114))/14)


def test_recent_split_does_not_repeat_full_backfill(monkeypatch):
    from scripts import fetch_data
    engine=create_engine('sqlite://');Base.metadata.create_all(engine)
    now=datetime.now(timezone.utc)
    day=pd.Timestamp(now.date()).to_pydatetime()
    with engine.begin() as c:
        c.execute(PriceHistoryState.__table__.insert(),dict(ticker='AAPL',backfilled_at=now,coverage_start=day))
        c.execute(StockPrice.__table__.insert(),dict(ticker='AAPL',date=day,open=100,high=102,low=99,close=101,volume=100))
    monkeypatch.setattr(fetch_data,'engine',engine)
    calls=[]
    def download(ticker,**kwargs):
        calls.append(kwargs)
        return pd.DataFrame({'Open':[100.], 'High':[102.], 'Low':[99.], 'Close':[101.], 'Volume':[100.], 'Stock Splits':[2.]},index=pd.DatetimeIndex([day],name='Date'))
    monkeypatch.setattr(fetch_data,'require_downloader',download)
    fetch_data.fetch_ticker_data('AAPL');fetch_data.fetch_ticker_data('AAPL')
    assert len(calls)==2 and all('start' in call for call in calls)
    def fail(*args,**kwargs):
        raise RuntimeError('provider failed')
    monkeypatch.setattr(fetch_data,'require_downloader',fail)
    with pytest.raises(RuntimeError):fetch_data.fetch_ticker_data('AAPL')
    with engine.connect() as c:
        assert c.scalar(StockPrice.__table__.select().with_only_columns(StockPrice.close))==101


def test_provisional_completed_and_price_basis_coverage():
    from backend.models import StockObservation
    engine=create_engine('sqlite://');Base.metadata.create_all(engine)
    with engine.begin() as c:
        c.execute(StockPrice.__table__.insert(),[dict(ticker='AAPL',date=datetime(2026,1,d),open=100,high=102,low=99,close=101,volume=100) for d in (2,5)])
        c.execute(StockObservation.__table__.insert(),[dict(ticker='AAPL',date=datetime(2026,1,d),observed_at=datetime(2026,1,d,h,tzinfo=timezone.utc)) for d,h in ((2,22),(5,17))])
    result=report(engine,'AAPL',now=datetime(2026,1,5,18,tzinfo=timezone.utc))
    assert [r['session_status'] for r in result['series']]==['completed','provisional']
    with engine.begin() as c:
        c.execute(PriceHistoryState.__table__.insert(),dict(ticker='AAPL',coverage_start=datetime(2026,1,5),backfilled_at=datetime(2026,1,5,tzinfo=timezone.utc)))
    result=report(engine,'AAPL',now=datetime(2026,1,5,18,tzinfo=timezone.utc))
    assert len(result['series'])==1
