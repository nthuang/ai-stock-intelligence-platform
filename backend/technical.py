"""Causal daily technical indicators; see docs/financial-methodology.md for conventions."""
from datetime import datetime, timezone
import os
import numpy as np
import pandas as pd
from sqlalchemy import select
from backend.market_history import policy, eligible
from backend.models import StockPrice, StockObservation, PriceHistoryState
from backend.market_calendar import year_schedule, session_bounds, market_state
from backend.technical_indicators import FORMULAS,VERSION as INDICATOR_VERSION,Parameters

SMA = (20, 50, 100, 200)
EMA = (12, 26, 50, 200)
METHOD = {
    'price_basis': 'Yahoo auto_adjust=False OHLC: provider split-adjusted, not dividend-adjusted. No Adj Close mixing.',
    'smoothing': 'SMA-seeded EMA alpha=2/(n+1); Wilder alpha=1/n. Missing/invalid sessions reset smoothing.',
    'cutoff': 'Session-date replay of currently stored provider history, NOT vintage point-in-time prices. Historical revisions may be present.',
    'limitations': 'Lagging descriptive indicators, not predictions or buy/sell recommendations. Thresholds and crossovers can whipsaw. Use with business and risk context.',
    'formulas': {'sma': 'mean(close, n)', 'ema': 'SMA-seeded EMA(close, n, alpha=2/(n+1))',
                 'rsi_14': '100 * Wilder(gains,14)/(Wilder(gains,14)+Wilder(losses,14))',
                 'macd': 'EMA12 - EMA26; signal=EMA9(MACD); histogram=MACD-signal',
                 'bollinger': 'SMA20 +/- 2 * population std(close,20)',
                 'atr_14': 'Wilder(max(high-low,abs(high-prev_close),abs(low-prev_close)),14)',
                 'adx_14': 'Wilder(100*abs(+DI - -DI)/(+DI + -DI),14)',
                 'obv': 'zero seed; accumulate sign(close change)*volume; reset after gaps',
                 'high_low_52w': '252-session high/low extrema',
                 'support_resistance': 'prior 20-session low/high extrema, excluding current session',
                 'distance_pct': '100*(close/moving_average-1)'},
    'minimum_sessions': {'sma': 'n', 'ema': 'n', 'rsi_14': 15, 'macd': 26, 'macd_signal': 34, 'bollinger': 20, 'atr_14': 15, 'adx_14': 28, 'obv': 1, 'high_52w': 252, 'support_20': 21},
}
METHOD['formulas'].update(FORMULAS)
METHOD['version']=INDICATOR_VERSION
METHOD['minimum_sessions'].update(stochastic_k=14,stochastic_d=16,cci=20,williams_r=14,roc_pct=13,cmf=20,
    relative_volume=21,sma_20_slope_pct=25,historical_volatility_pct=21,volatility_regime=147)


def smooth(values, n, alpha=None):
    """Seed with n consecutive observations; reset after any invalid value."""
    alpha = 1 / n if alpha is None else alpha
    result = pd.Series(np.nan, index=values.index, dtype=float)
    seed, previous = [], None
    for day, value in values.items():
        if not np.isfinite(value):
            seed, previous = [], None
            continue
        if previous is None:
            seed.append(value)
            if len(seed) < n:
                continue
            previous = float(np.mean(seed))
        else:
            previous += alpha * (value - previous)
        result.loc[day] = previous
    return result


def calculate(frame,parameters=None):
    """Input is one symbol indexed by exchange sessions, including missing rows."""
    out = frame[['open', 'high', 'low', 'close', 'volume']].apply(pd.to_numeric, errors='coerce').copy()
    valid = np.isfinite(out).all(axis=1) & (out[['open', 'high', 'low', 'close']] > 0).all(axis=1) & (out.volume >= 0)
    valid &= (out.high >= out[['open', 'close', 'low']].max(axis=1)) & (out.low <= out[['open', 'close']].min(axis=1))
    out.loc[~valid, :] = np.nan
    c, h, l, v = out.close, out.high, out.low, out.volume
    for n in SMA:
        out[f'sma_{n}'] = c.rolling(n).mean()
        out[f'distance_sma_{n}_pct'] = (c / out[f'sma_{n}'] - 1) * 100
    for n in EMA:
        out[f'ema_{n}'] = smooth(c, n, 2 / (n + 1))
        out[f'distance_ema_{n}_pct'] = (c / out[f'ema_{n}'] - 1) * 100
    delta = c.diff()
    gain, loss = smooth(delta.clip(lower=0), 14), smooth(-delta.clip(upper=0), 14)
    out['rsi_14'] = 100 * gain / (gain + loss)  # flat prices: undefined, not fabricated 50
    out['macd'] = out.ema_12 - out.ema_26
    out['macd_signal'] = smooth(out.macd, 9, 2 / 10)
    out['macd_histogram'] = out.macd - out.macd_signal
    out['bb_middle'] = out.sma_20
    out['bb_upper'] = out.sma_20 + 2 * c.rolling(20).std(ddof=0)
    out['bb_lower'] = out.sma_20 - 2 * c.rolling(20).std(ddof=0)
    tr = pd.concat([h-l, (h-c.shift()).abs(), (l-c.shift()).abs()], axis=1).max(axis=1)
    tr = tr.where(c.notna() & c.shift().notna())
    out['atr_14'] = smooth(tr, 14)
    up, down = h.diff(), -l.diff()
    plus = up.where((up > down) & (up > 0), 0).where(tr.notna())
    minus = down.where((down > up) & (down > 0), 0).where(tr.notna())
    out['plus_di_14'] = 100 * smooth(plus, 14) / out.atr_14.replace(0, np.nan)
    out['minus_di_14'] = 100 * smooth(minus, 14) / out.atr_14.replace(0, np.nan)
    total = out.plus_di_14 + out.minus_di_14
    dx = 100 * (out.plus_di_14 - out.minus_di_14).abs() / total.replace(0, np.nan)
    out['adx_14'] = smooth(dx, 14)
    obv, accumulator = [], None
    for close, volume, change in zip(c, v, delta):
        if pd.isna(close):
            accumulator = None
        elif accumulator is None:
            accumulator = 0.0
        else:
            accumulator += np.sign(change) * volume
        obv.append(accumulator)
    out['obv'] = obv
    out['high_52w'] = h.rolling(252).max()
    out['low_52w'] = l.rolling(252).min()
    out['support_20'] = l.shift().rolling(20).min()
    out['resistance_20'] = h.shift().rolling(20).max()
    out['valid'] = valid
    from backend.technical_indicators import extend
    out=extend(out,parameters)
    return out.replace([np.inf, -np.inf], np.nan)


def events(frame):
    result = []
    pairs = [('sma_20_50', frame.sma_20 - frame.sma_50),
             ('sma_50_200', frame.sma_50 - frame.sma_200),
             ('ema_12_26', frame.ema_12 - frame.ema_26),
             ('macd_signal', frame.macd - frame.macd_signal),
             ('rsi_30', frame.rsi_14 - 30), ('rsi_70', frame.rsi_14 - 70)]
    for name, difference in pairs:
        for direction, mask in [('above', (difference > 0) & (difference.shift() <= 0)),
                                ('below', (difference < 0) & (difference.shift() >= 0))]:
            result.extend({'date': day.date().isoformat(), 'indicator': name, 'direction': direction}
                          for day in frame.index[mask])
    return sorted(result, key=lambda event: (event['date'], event['indicator']))


def report(engine, ticker, *, start=None, end=None, cutoff=None, now=None,parameters=None,structure_parameters=None,synthetic=False,market_mode='retrospective'):
    now = now or datetime.now(timezone.utc)
    boundary = cutoff or now
    boundary = min(boundary, now)
    session_day = boundary.astimezone(timezone.utc).date()
    last_date = min(end or session_day, session_day)
    prices, observations = StockPrice.__table__, StockObservation.__table__
    if synthetic:
        if os.getenv('DATA_MODE')!='demo' or ticker!='DEMO':raise ValueError('Synthetic technical history is DEMO-only in offline mode')
        from backend.technical_demo import frame
        fixture=frame();fixture=fixture.loc[fixture.index.date<=last_date]
        rows=[{'date':day,**row.to_dict(),'observed_at':None} for day,row in fixture.iterrows()]
    else:
        with engine.connect() as connection:
            coverage = connection.scalar(select(PriceHistoryState.coverage_start).where(PriceHistoryState.ticker == ticker))
            rows = connection.execute(select(prices, observations.c.observed_at).outerjoin(observations,
                (prices.c.date == observations.c.date) & (prices.c.ticker == observations.c.ticker)).where(
                prices.c.ticker == ticker, prices.c.date >= (coverage or datetime(1900, 1, 1)), prices.c.date <= datetime.combine(last_date, datetime.max.time()))
                .order_by(prices.c.date.desc()).limit(1500)).mappings().all()
    basis = policy(market_mode, boundary)
    if market_mode == 'strict':
        rows = eligible(rows, market_mode, boundary)
        cutoff = boundary
    base = {'market_policy': basis, 'ticker': ticker, 'methodology': {**METHOD, 'cutoff': basis['notice']}, 'series': [], 'events': [], 'latest': None,
            'analysis_cutoff': boundary.isoformat(), 'status': 'unavailable','synthetic':synthetic}
    if synthetic:base['methodology']={**METHOD,'price_basis':'Explicit fictional DEMO OHLCV, not Yahoo prices or actual investment performance.'}
    if not rows:
        return base
    raw = pd.DataFrame(rows).sort_values('date').set_index('date')
    schedules = pd.concat([year_schedule(y) for y in range(raw.index[0].year, last_date.year + 1)])
    dates = schedules.index[(schedules.index >= raw.index[0]) & (schedules.index.date <= last_date)]
    if synthetic:dates=dates[dates<=raw.index[-1]] # fixture has a declared finite horizon
    # A historical intraday cutoff cannot reconstruct that day's final candle.
    if cutoff is not None:
        dates = dates[[session_bounds(d.date().isoformat())[1] <= boundary for d in dates]]
    else:
        dates = dates[dates <= raw.index[-1]]
    if dates.empty:
        return base
    aligned = raw.reindex(dates)
    configured=Parameters.model_validate(parameters or {})
    calculated = calculate(aligned,configured.model_dump())
    from backend.market_structure import analyze
    closed=calculated.loc[[session_bounds(day.date().isoformat())[1]<=boundary for day in calculated.index]]
    structure=analyze(closed,structure_parameters,session_close=lambda day:session_bounds(day)[1])
    all_events = events(calculated)
    shown = calculated.loc[str(start):] if start else calculated
    series = []
    for day, row in shown.iterrows():
        stamp = aligned.loc[day, 'observed_at']
        observed = None if pd.isna(stamp) else pd.Timestamp(stamp)
        if observed is not None and observed.tzinfo is None:
            observed = observed.tz_localize('UTC')
        close_time = session_bounds(day.date().isoformat())[1]
        status = 'completed' if observed is not None and observed >= close_time and close_time <= boundary else 'provisional'
        if observed is None:
            status = 'unknown'
        series.append({'date': day.date().isoformat(), **{key: (bool(value) if key == 'valid' else None if pd.isna(value) else float(value)) for key, value in row.items()},
                       'session_status': status, 'observed_at': observed.isoformat() if observed is not None else None})
    selected_events = [dict(event, session_status=next(r['session_status'] for r in series if r['date'] == event['date']))
                       for event in all_events if series and series[0]['date'] <= event['date'] <= series[-1]['date']]
    latest = series[-1] if series else None
    observations_text = []
    if latest:
        for key in ('distance_sma_200_pct', 'rsi_14', 'adx_14', 'atr_14'):
            value = latest[key]
            observations_text.append(f'{key}: {value:.2f}' if value is not None else f'{key}: unavailable (insufficient or invalid observations).')
        rsi = latest['rsi_14']
        if rsi is not None:
            observations_text.append('RSI is above the conventional 70 threshold; momentum can remain elevated.' if rsi > 70 else
                                     'RSI is below the conventional 30 threshold; weakness can persist.' if rsi < 30 else
                                     'RSI lies between the conventional 30 and 70 thresholds; this is not a forecast.')
        distance = latest['distance_sma_200_pct']
        if distance is not None:
            observations_text.append(f'The close is {abs(distance):.2f}% {"above" if distance >= 0 else "below"} its 200-session SMA; this describes trend position, not a trading opportunity.')
    return {**base, 'status': 'ok' if latest and latest['valid'] else 'unavailable', 'series': series,
            'analysis':structure,'parameters':configured.model_dump(),
            'events': selected_events, 'latest': latest, 'observations': observations_text,
            'availability': {'first_stored_session': raw.index[0].date().isoformat(), 'stored_observations': len(raw),
                             'missing_or_invalid_sessions': int((~calculated.valid).sum()),
                             'stale': not latest or latest['date'] < market_state(now)['latest_completed_session'],
                             'mode': os.getenv('DATA_MODE', 'live')}}
