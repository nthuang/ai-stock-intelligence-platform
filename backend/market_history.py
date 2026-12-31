"""Price availability is separate from the session selected for analysis."""
from datetime import timezone
from statistics import mean, stdev
from typing import Literal

from backend.market_calendar import session_bounds, year_schedule

MarketMode = Literal['retrospective', 'strict']


def policy(mode, cutoff):
    if mode == 'retrospective':
        return dict(market_mode=mode, observation_cutoff=None,
                    notice='Retrospective session analysis uses current stored revisions. Historical versions may differ.')
    if mode != 'strict' or cutoff is None or cutoff.tzinfo is None:
        raise ValueError('Strict market analysis requires a timezone-aware cutoff')
    return dict(market_mode=mode, observation_cutoff=cutoff.astimezone(timezone.utc).isoformat(),
                notice='Strict availability includes only recorded closes observed by the cutoff. Missing or replaced versions cannot be reconstructed.')


def eligible(rows, mode, cutoff):
    policy(mode, cutoff)
    if mode == 'retrospective':
        return rows
    result = []
    for row in rows:
        stamp = row['observed_at']
        if stamp is None:
            continue
        if stamp.tzinfo is None:  # SQLite stores UTC without its offset
            stamp = stamp.replace(tzinfo=timezone.utc)
        bounds = session_bounds(row['date'].date().isoformat())
        if bounds and bounds[1] <= stamp <= cutoff:
            result.append(row)
    return result


def derive(rows, *, preserve_initial_signal=False):
    """Rebuild legacy display columns in ascending order without crossing gaps."""
    previous = {}
    history = {}
    days = {}
    for row in sorted(rows, key=lambda r: r['date']):
        ticker, day = row['ticker'], row['date'].date()
        if day.year not in days:
            days[day.year] = {d.date(): i for i, d in enumerate(year_schedule(day.year).index)}
        index = days[day.year].get(day)
        last = previous.get(ticker)
        if last is None or index is None or not (
                (last[0] == day.year and last[1] + 1 == index) or
                (last[0] == day.year - 1 and index == 0 and last[1] == len(days[last[0]]) - 1)):
            history[ticker] = []
        previous[ticker] = (day.year, index) if index is not None else None
        window = history[ticker] = (history[ticker] + [row['close']])[-30:]
        recent = window[-8:]
        changes = [(b / a - 1) * 100 for a, b in zip(recent, recent[1:])] if len(recent) == 8 else []
        change = (window[-1] / window[-2] - 1) * 100 if len(window) >= 2 else None
        # A current feed may carry an opening signal from a prior session
        # outside its stored range. Never carry it into historical analysis.
        initial = preserve_initial_signal and last is None and row.get('daily_return_pct') is not None
        row.update(daily_return_pct=row['daily_return_pct'] if initial else change, ma_7=mean(window[-7:]) if len(window)>=7 else None,
                   ma_30=mean(window) if len(window)==30 else None,
                   volatility_7=stdev(changes) if changes else None,
                   signal=row['signal'] if initial else None if change is None else 'BIG_GAIN' if change > 3 else 'BIG_DROP' if change < -3 else 'NORMAL')
    return rows


def benchmark_allowed(symbol):
    import os
    return symbol not in ('SPY', 'QQQ') or os.getenv('BENCHMARKS_VERIFIED', 'yes') == 'yes'


def closes():
    from sqlalchemy import select
    from backend.models import StockPrice, StockObservation
    return select(StockPrice.date, StockPrice.ticker, StockPrice.close, StockObservation.observed_at).outerjoin(
        StockObservation.__table__, (StockObservation.date == StockPrice.date) &
        (StockObservation.ticker == StockPrice.ticker))
