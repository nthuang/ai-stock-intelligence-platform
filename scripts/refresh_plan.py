"""Preview only. No process scheduler or provider dispatch is installed."""
from datetime import timedelta
from backend.market_calendar import market_state, session_bounds

# Minutes after close, logical and HTTP ceilings per daily batch (three companies).
# No optional research in the default plan.
BATCHES = {
    'market': (15,5,12),
    'snapshots': (30,3,5),
    'sec_facts': (60,7,7),
    'filings': (75,3,3),
    'news': (90,6,6),
    'sentiment': (105,0,0),
    'research': (110,5,5),
}


def preview(now, *, completed=(), reserved=(), fresh=(), budget=None, include_research=False):
    """Return immutable work keys and blocking reasons. Never acquire a lease here."""
    if not now.tzinfo:
        raise ValueError('Aware schedule time required')
    day=market_state(now)['market_date']
    session=session_bounds(day)
    if not session:return []
    plan=[]
    for name,(delay,logical,http) in BATCHES.items():
        if name=='research' and not include_research:continue
        due=session[1]+timedelta(minutes=delay)
        key=f'{day}:{name}'
        reason='due'
        if key in completed or name in fresh:reason='covered'
        elif key in reserved:reason='review ambiguous attempt'
        elif now<due:reason='waiting'
        elif http and (budget is None or budget.get(name,0)<http):reason='budget unavailable'
        elif name=='sentiment' and 'news' not in fresh and day+':news' not in completed:reason='await news'
        elif name=='research' and not all(k in fresh or day+':'+k in completed for k in ('market','sentiment')):
            reason='await evidence'
        plan.append(dict(key=key,enabled=False,due=due.isoformat(),reason=reason,
                         max_logical=logical,max_http=http))
    return plan


if __name__=='__main__':
    from datetime import datetime,timezone
    import json
    print(json.dumps(preview(datetime.now(timezone.utc)),indent=2))
