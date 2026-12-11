"""Explicit fictional daily OHLCV for DEMO; never replaces real-company fixtures."""
import numpy as np
import pandas as pd
from backend.market_calendar import year_schedule

VERSION='synthetic-technical-demo-v1'


def frame():
    schedule=pd.concat([year_schedule(year) for year in (2024,2025,2026)])
    dates=schedule.index[(schedule.index>='2024-01-02')&(schedule.index<='2026-06-30')]
    x=np.arange(len(dates),dtype=float)
    close=100+.035*x+4*np.sin(x/9)+1.5*np.sin(x/2.3)
    volume=1_000_000*(1+.2*np.sin(x/7))
    return pd.DataFrame({'open':close-.4*np.cos(x),'high':close+1,'low':close-1,'close':close,'volume':volume},index=dates)


def risk(cutoff,sessions=21,window=60):
    from backend.quantitative import metrics
    prices=frame();prices=prices.loc[[year_schedule(day.year).loc[day,'market_close']<=cutoff for day in prices.index]]
    if prices.empty:return {'status':'unavailable','stocks':[],'synthetic':True}
    records=[]
    for index,(day,row) in enumerate(prices.iterrows()):
        records.append({'ticker':'DEMO','date':day,'close':row.close,'volume':row.volume})
        records.append({'ticker':'DEMO_BENCH','date':day,'close':100+.025*index+2*np.sin(index/20),'volume':1_000_000})
    return {**metrics(pd.DataFrame(records),['DEMO'],'DEMO_BENCH',sessions=sessions,window=window,as_of=prices.index[-1]),
        'synthetic':True,'benchmark_note':'Fictional DEMO_BENCH, not actual SPY or QQQ performance.'}
