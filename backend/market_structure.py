"""Bounded geometric observations using only confirmed pivots and closed bars.

No success probabilities, trading signals, optimization or future price targets.
Pure callers receive session dates; API callers supply actual exchange close times.
"""
from hashlib import sha256
import json
import numpy as np
from pydantic import BaseModel,ConfigDict,Field

VERSION='confirmed-market-structure-v1'


class Parameters(BaseModel):
    model_config=ConfigDict(extra='forbid')
    pivot_window: int=Field(default=2,ge=1,le=5)
    lookback: int=Field(default=120,ge=30,le=252)
    tolerance: float=Field(default=.02,ge=.005,le=.05)


def analyze(frame,parameters=None,session_close=None):
    p=Parameters.model_validate(parameters or {});n=len(frame);w=p.pivot_window;tol=p.tolerance
    dates=[day.date().isoformat() for day in frame.index]
    def stamp(index):
        return session_close(dates[index]).isoformat() if session_close else None
    def identity(*values):return sha256(json.dumps([VERSION,*values],sort_keys=True).encode()).hexdigest()[:24]
    pivots=[]
    for i in range(max(w,n-p.lookback),n-w):
        window=frame.iloc[i-w:i+w+1]
        if not window.valid.all():continue
        for kind,key,comparison in [('high','high',max),('low','low',min)]:
            value=float(frame.iloc[i][key]);others=np.delete(window[key].to_numpy(),w)
            if (value>comparison(others) if kind=='high' else value<comparison(others)):
                pivots.append({'id':identity(kind,dates[i],value),'kind':kind,'date':dates[i],'price':value,
                    'confirmable_date':dates[i+w],'confirmation_timestamp':stamp(i+w),'index':i,'known_index':i+w})
    pivots.sort(key=lambda item:(item['index'],item['kind']))
    ambiguous={item['index'] for item in pivots if sum(other['index']==item['index'] for other in pivots)>1}
    alternating=[]
    for item in pivots:
        if item['index'] in ambiguous:continue
        if alternating and alternating[-1]['kind']==item['kind']:
            if (item['price']>alternating[-1]['price'])==(item['kind']=='high'):alternating[-1]=item
        else:alternating.append(item)
    patterns=[]
    def pattern(kind,points,upper,lower,direction):
        known=max(item['known_index'] for item in points);confirmed=None;invalid=None
        for index in range(known,n):
            if not frame.iloc[index].valid:break # no bridge across missing sessions
            close=float(frame.iloc[index].close);top,bottom=upper(index),lower(index)
            if confirmed is None:
                if direction>=0 and close>top*(1+tol/2):confirmed=index;side=1
                elif direction<=0 and close<bottom*(1-tol/2):confirmed=index;side=-1
                elif direction==1 and close<bottom*(1-tol):invalid=index;break
                elif direction==-1 and close>top*(1+tol):invalid=index;break
            elif (side==1 and close<bottom*(1-tol)) or (side==-1 and close>top*(1+tol)):
                invalid=index;break
        volume=None if confirmed is None or not np.isfinite(frame.iloc[confirmed].get('relative_volume',np.nan)) else bool(frame.iloc[confirmed].relative_volume>=1.5)
        patterns.append({'id':'pattern_'+identity(kind,[item['id'] for item in points]),'kind':kind,
            'status':'invalidated' if invalid is not None else 'confirmed' if confirmed is not None else 'candidate',
            'start':points[0]['date'],'end':points[-1]['date'],'candidate_date':dates[known],
            'confirmation_date':dates[confirmed] if confirmed is not None else None,
            'confirmation_timestamp':stamp(confirmed) if confirmed is not None else None,
            'invalidated_date':dates[invalid] if invalid is not None else None,
            'direction':None if confirmed is None else ('up' if side==1 else 'down'),
            'upper_level':float(upper(known)),'lower_level':float(lower(known)),
            'pivot_ids':[item['id'] for item in points],'tolerance_pct':100*tol,'volume_confirmation':volume,
            'rule':'Predefined geometry and close beyond neckline/boundary after all pivots were confirmable; not a prediction.'})
    for end in range(3,len(alternating)+1):
        points=alternating[end-3:end];a,b,c=points
        near=abs(a['price']/c['price']-1)<=tol
        if near and a['kind']=='high' and b['price']<min(a['price'],c['price'])*(1-tol):
            pattern('double_top',points,lambda i,x=max(a['price'],c['price']):x,lambda i,x=b['price']:x,-1)
        if near and a['kind']=='low' and b['price']>max(a['price'],c['price'])*(1+tol):
            pattern('double_bottom',points,lambda i,x=b['price']:x,lambda i,x=min(a['price'],c['price']):x,1)
        if end>=5:
            points=alternating[end-5:end];a,b,c,d,e=points
            neck=lambda i,b=b,d=d:b['price']+(d['price']-b['price'])*(i-b['index'])/(d['index']-b['index'])
            if abs(a['price']/e['price']-1)<=tol:
                if a['kind']=='high' and c['price']>max(a['price'],e['price'])*(1+tol):
                    pattern('head_shoulders',points,lambda i,x=c['price']:x,neck,-1)
                if a['kind']=='low' and c['price']<min(a['price'],e['price'])*(1-tol):
                    pattern('inverse_head_shoulders',points,neck,lambda i,x=c['price']:x,1)
        if end>=6:
            points=alternating[end-6:end];highs=[i for i in points if i['kind']=='high'];lows=[i for i in points if i['kind']=='low']
            top=np.polyfit([i['index'] for i in highs],[i['price'] for i in highs],1)
            bottom=np.polyfit([i['index'] for i in lows],[i['price'] for i in lows],1)
            scale=np.mean([i['price'] for i in points]);flat=tol*scale/20
            if any(abs(np.polyval(top if i['kind']=='high' else bottom,i['index'])-i['price'])>tol*scale for i in points):continue
            start=points[0]['index'];known=max(i['known_index'] for i in points)
            initial=np.polyval(top,start)-np.polyval(bottom,start);final=np.polyval(top,known)-np.polyval(bottom,known)
            if initial<=0 or final<=0:continue
            kind=None
            if abs(top[0])<=flat and abs(bottom[0])<=flat and final/scale<=.15:kind='rectangle'
            elif final<.8*initial:
                if abs(top[0])<=flat and bottom[0]>flat:kind='ascending_triangle'
                elif top[0]<-flat and abs(bottom[0])<=flat:kind='descending_triangle'
                elif top[0]<-flat and bottom[0]>flat:kind='symmetrical_triangle'
            if kind:pattern(kind,points,lambda i,t=top:float(np.polyval(t,i)),lambda i,t=bottom:float(np.polyval(t,i)),0)
    candles=[];events=[]
    for index in range(max(0,n-p.lookback),n):
        row=frame.iloc[index]
        if not row.valid:continue
        o,h,l,c=map(float,(row.open,row.high,row.low,row.close));body=abs(c-o);span=h-l
        upper=h-max(o,c);lower=min(o,c)-l;names=[]
        prior=frame.iloc[index-1] if index>0 and frame.iloc[index-1].valid else None
        if span>0:
            if body/span<=.1:names.append('doji')
            if .1<body/span<=.35 and lower>=2*body and upper<=.5*body and index>=3 and frame.valid.iloc[index-3:index].all() and c<frame.close.iloc[index-3]:names.append('hammer')
            if .1<body/span<=.35 and upper>=2*body and lower<=.5*body and index>=3 and frame.valid.iloc[index-3:index].all() and c>frame.close.iloc[index-3]:names.append('shooting_star')
        if prior is not None:
            if prior.close<prior.open and c>o and o<=prior.close and c>=prior.open and body>abs(prior.close-prior.open):names.append('bullish_engulfing')
            if prior.close>prior.open and c<o and c<=prior.open and o>=prior.close and body>abs(prior.close-prior.open):names.append('bearish_engulfing')
            if l>prior.high*1.005:events.append({'kind':'gap_up','date':dates[index],'level':float(prior.high),'confirmation_timestamp':stamp(index)})
            if h<prior.low*.995:events.append({'kind':'gap_down','date':dates[index],'level':float(prior.low),'confirmation_timestamp':stamp(index)})
        for name in names:candles.append({'id':'candle_'+identity(name,dates[index]),'kind':name,'status':'confirmed','start':dates[index-1] if 'engulfing' in name else dates[index],
            'end':dates[index],'confirmation_date':dates[index],'confirmation_timestamp':stamp(index),'rule':'Closed-bar geometry, not a future-return prediction.'})
        for kind,key,direction in [('breakout','resistance_20',1),('breakdown','support_20',-1)]:
            level=row.get(key,np.nan)
            if np.isfinite(level) and (c>level*(1+tol/2) if direction==1 else c<level*(1-tol/2)):
                events.append({'kind':kind,'date':dates[index],'level':float(level),'confirmation_timestamp':stamp(index),
                    'volume_confirmation':None if not np.isfinite(row.get('relative_volume',np.nan)) else bool(row.relative_volume>=1.5)})
        for event in events[-20:]:
            if event['kind'] not in ('breakout','breakdown') or not 1<=index-dates.index(event['date'])<=5:continue
            level=event['level'];up=event['kind']=='breakout'
            if (l<=level*(1+tol/2) and c>=level if up else h>=level*(1-tol/2) and c<=level):
                events.append({'kind':'retest','date':dates[index],'level':level,'original_break_date':event['date'],'confirmation_timestamp':stamp(index)});break
        if index>=5 and frame.valid.iloc[index-5:index+1].all() and np.isfinite(row.get('sma_20_slope_pct',np.nan)) and row.sma_20_slope_pct>0 and abs(c/row.sma_20-1)<=tol and frame.close.iloc[index-5:index].max()>row.sma_20*(1+tol):
            events.append({'kind':'pullback','date':dates[index],'level':float(row.sma_20),'confirmation_timestamp':stamp(index)})
    highs=[i for i in pivots if i['kind']=='high'];lows=[i for i in pivots if i['kind']=='low']
    def relation(points):
        if len(points)<2:return None
        delta=points[-1]['price']/points[-2]['price']-1
        return 'higher' if delta>tol else 'lower' if delta<-tol else 'similar'
    high_relation,low_relation=relation(highs),relation(lows)
    trend='higher_highs_higher_lows' if high_relation==low_relation=='higher' else 'lower_highs_lower_lows' if high_relation==low_relation=='lower' else 'mixed' if highs and lows else 'unavailable'
    zones=[]
    for point in pivots[-24:]:
        kind='resistance' if point['kind']=='high' else 'support'
        if any(z['kind']==kind and abs(z['center']/point['price']-1)<=tol for z in zones):continue
        zones.append({'kind':kind,'center':point['price'],'lower':point['price']*(1-tol/2),'upper':point['price']*(1+tol/2),
            'pivot_date':point['date'],'confirmable_date':point['confirmable_date'],'pivot_id':point['id']})
    return {'methodology_version':VERSION,'parameters':p.model_dump(),'pivots':pivots[-100:],
        'patterns':sorted(patterns,key=lambda x:(x['candidate_date'],x['id']))[-50:],'candlesticks':candles[-50:],
        'events':events[-100:],'zones':zones,'trend_structure':trend,'high_relation':high_relation,'low_relation':low_relation,
        'limitation':'Confirmed means predefined geometry/close rules, not predictive validity. Current revised price history is not a vintage dataset. Zones are not guaranteed boundaries.'}
