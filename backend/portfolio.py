"""Single-owner, long-only, decimal FIFO ledger. No brokerage calls or tax claims."""
from collections import defaultdict
from datetime import datetime,timezone
from decimal import Decimal,localcontext
from threading import Lock
from typing import Literal
from uuid import uuid4
import math
import time
from pydantic import BaseModel,ConfigDict,Field,field_validator,model_validator
from sqlalchemy import select,func,text
from backend.models import Portfolio,PortfolioTransaction,StockPrice,StockObservation
from backend.news_cache import digest
from backend.financial_data import utc
from backend.screening import closed_session,ReadEngine
from backend.market_calendar import session_bounds

VERSION='decimal-fifo-portfolio-v1'
OWNER='local-owner' # One configured local owner. This is NOT multi-tenant identity.
_lock=Lock()
ZERO=Decimal('0')


def reader(engine):return engine if isinstance(engine,ReadEngine) else ReadEngine(engine,time.monotonic()+20)


class Contract(BaseModel):model_config=ConfigDict(extra='forbid')


class CreatePortfolio(Contract):
    name:str=Field(min_length=1,max_length=120)
    currency:str=Field(default='USD',pattern='^[A-Z]{3}$')
    flow_convention:Literal['unverified','start_of_day']='unverified'


class Transaction(Contract):
    idempotency_key:str=Field(min_length=8,max_length=80)
    kind:Literal['buy','sell','deposit','withdrawal','dividend','fee','split']
    occurred_at:datetime
    currency:str=Field(pattern='^[A-Z]{3}$')
    ticker:str|None=Field(default=None,pattern=r'^[A-Z]{1,5}(?:-[A-Z])?$')
    quantity:Decimal=Field(default=ZERO,ge=0,max_digits=28,decimal_places=10)
    price:Decimal=Field(default=ZERO,ge=0,max_digits=28,decimal_places=10)
    cash_amount:Decimal=Field(default=ZERO,ge=0,max_digits=28,decimal_places=10)
    fees:Decimal=Field(default=ZERO,ge=0,max_digits=28,decimal_places=10)
    notes:str=Field(default='',max_length=500)
    duplicate_acknowledged:bool=False

    @field_validator('quantity','price','cash_amount','fees',mode='before')
    @classmethod
    def exact(cls,value):
        if isinstance(value,(float,bool)):raise ValueError('Use decimal strings, not floating-point transaction amounts')
        return value

    @field_validator('occurred_at')
    @classmethod
    def aware(cls,value):
        if value.tzinfo is None or value>datetime.now(timezone.utc):raise ValueError('Transaction timestamp must be aware and nonfuture')
        return value

    @model_validator(mode='after')
    def consistency(self):
        if self.kind in ('buy','sell'):
            if not self.ticker or self.quantity<=0 or self.price<=0 or self.cash_amount:raise ValueError('Trades require ticker, positive shares/price, zero cash_amount')
        elif self.kind=='split':
            if not self.ticker or self.quantity<=0 or self.price or self.cash_amount or self.fees:raise ValueError('Split requires ticker and positive ratio in quantity only')
        else:
            if self.cash_amount<=0 or self.quantity or self.price or self.fees:raise ValueError('Cash entries require positive cash_amount only')
            if (self.kind=='dividend') != bool(self.ticker):raise ValueError('Only dividends have a ticker among cash-only entries')
        return self


def book(transactions):
    """Replay in caller-specified chronological order; any deficit rejects the book."""
    with localcontext() as context:
        context.prec=60
        lots=defaultdict(list);realized=defaultdict(lambda:ZERO);cash=ZERO;deposits=ZERO;withdrawals=ZERO;dividends=ZERO;fees=ZERO;standalone=ZERO;splits=[]
        for tx in transactions:
            kind=tx['kind'];ticker=tx.get('ticker');q=Decimal(tx.get('quantity','0'));price=Decimal(tx.get('price','0'));amount=Decimal(tx.get('cash_amount','0'));fee=Decimal(tx.get('fees','0'))
            if kind=='deposit':cash+=amount;deposits+=amount
            elif kind=='withdrawal':cash-=amount;withdrawals+=amount
            elif kind=='dividend':cash+=amount;dividends+=amount
            elif kind=='fee':cash-=amount;fees+=amount;standalone+=amount
            elif kind=='buy':lots[ticker].append({'quantity':q,'basis':q*price+fee});cash-=q*price+fee;fees+=fee
            elif kind=='sell':
                if sum((lot['quantity'] for lot in lots[ticker]),ZERO)<q:raise ValueError('Insufficient holdings; short sales are unsupported')
                remaining=q;basis=ZERO
                while remaining:
                    lot=lots[ticker][0];taken=min(remaining,lot['quantity']);cost=lot['basis']*taken/lot['quantity']
                    basis+=cost;remaining-=taken;lot['quantity']-=taken;lot['basis']-=cost
                    if not lot['quantity']:lots[ticker].pop(0)
                cash+=q*price-fee;fees+=fee;realized[ticker]+=q*price-fee-basis
            elif kind=='split':
                if not lots[ticker]:raise ValueError('Cannot split an empty position')
                for lot in lots[ticker]:lot['quantity']*=q
                splits.append({'ticker':ticker,'ratio':str(q),'occurred_at':tx['occurred_at']})
            else:raise ValueError('Unsupported transaction')
            if cash<0:raise ValueError('Insufficient cash at a transaction timestamp; margin is unsupported')
        positions=[{'ticker':ticker,'quantity':sum((lot['quantity'] for lot in values),ZERO),
            'cost_basis':sum((lot['basis'] for lot in values),ZERO),'realized_pnl':realized[ticker]} for ticker,values in sorted(lots.items()) if values]
        for row in positions:row['average_cost']=row['cost_basis']/row['quantity']
        return {'cash':cash,'deposits':deposits,'withdrawals':withdrawals,'net_contributions':deposits-withdrawals,
            'dividends':dividends,'fees':fees,'standalone_fees':standalone,'realized_pnl':sum(realized.values(),ZERO),
            'positions':positions,'splits':splits}


def get(connection,portfolio_id,owner=OWNER):
    row=connection.execute(select(Portfolio.__table__).where(Portfolio.id==str(portfolio_id),Portfolio.owner_id==owner)).mappings().first()
    if not row:raise LookupError('Portfolio not found')
    return dict(row)


def transactions(connection,portfolio_id,cutoff=None):
    query=select(PortfolioTransaction.__table__).where(PortfolioTransaction.portfolio_id==str(portfolio_id))
    if cutoff:query=query.where(PortfolioTransaction.occurred_at<=cutoff)
    rows=[dict(r) for r in connection.execute(query.order_by(PortfolioTransaction.occurred_at,PortfolioTransaction.created_at,PortfolioTransaction.id).limit(2001)).mappings()]
    if len(rows)>2000:raise ValueError('Portfolio ledger exceeds 2000-entry analysis bound')
    return rows


def create(engine,request,owner=OWNER):
    request=CreatePortfolio.model_validate(request)
    with _lock,engine.begin() as connection:
        if engine.dialect.name=='postgresql':connection.execute(text('SELECT pg_advisory_xact_lock(71490332)'))
        if connection.scalar(select(func.count()).select_from(Portfolio).where(Portfolio.owner_id==owner))>=20:raise ValueError('At most twenty portfolios')
        row={'id':str(uuid4()),'owner_id':owner,'name':request.name.strip(),'currency':request.currency,
            'created_at':datetime.now(timezone.utc),'settings':{'flow_convention':request.flow_convention}}
        if not row['name']:raise ValueError('Portfolio name cannot be blank')
        connection.execute(Portfolio.__table__.insert().values(**row))
    return row


def append(engine,portfolio_id,request,*,owner=OWNER,preview=False):
    request=Transaction.model_validate(request);payload=request.model_dump(mode='json',exclude={'idempotency_key','duplicate_acknowledged'})
    for key in ('quantity','price','cash_amount','fees'):payload[key]=format(getattr(request,key).normalize(),'f')
    payload['occurred_at']=request.occurred_at.astimezone(timezone.utc).isoformat()
    fingerprint=digest(payload);table=PortfolioTransaction.__table__
    with _lock,engine.begin() as connection:
        if engine.dialect.name=='postgresql':
            connection.execute(select(Portfolio.id).where(Portfolio.id==str(portfolio_id),Portfolio.owner_id==owner).with_for_update())
        portfolio=get(connection,portfolio_id,owner)
        if request.currency!=portfolio['currency']:raise ValueError('Transaction currency must match portfolio; no FX conversion')
        prior=connection.execute(select(table).where(table.c.portfolio_id==str(portfolio_id),table.c.idempotency_key==request.idempotency_key)).mappings().first()
        if prior:
            if prior['fingerprint']!=fingerprint:raise ValueError('Idempotency key was used with different transaction details')
            return {'transaction':dict(prior),'replayed':True,'preview':preview}
        if not request.duplicate_acknowledged and connection.scalar(select(table.c.id).where(table.c.portfolio_id==str(portfolio_id),table.c.fingerprint==fingerprint)):
            raise ValueError('Potential duplicate; explicitly acknowledge if this is an intentional identical transaction')
        existing=transactions(connection,portfolio_id)
        if len(existing)>=2000:raise ValueError('Portfolio ledger capacity reached')
        row={'id':str(uuid4()),'portfolio_id':str(portfolio_id),'idempotency_key':request.idempotency_key,'fingerprint':fingerprint,
            'occurred_at':request.occurred_at,'created_at':datetime.now(timezone.utc),'payload':payload}
        ordered=sorted([*existing,row],key=lambda r:(utc(r['occurred_at']),utc(r['created_at']),r['id']))
        ledger=book([r['payload'] for r in ordered])
        if len(ledger['positions'])>20:raise ValueError('At most twenty open positions')
        if not preview:connection.execute(table.insert().values(**row))
    return {'transaction':row,'replayed':False,'preview':preview,'resulting_book':ledger}


def _snapshot(engine,portfolio_id,*,cutoff=None,owner=OWNER,market_mode='retrospective'):
    from backend.market_history import eligible, policy
    engine=reader(engine)
    cutoff=cutoff or datetime.now(timezone.utc)
    if cutoff.tzinfo is None or cutoff>datetime.now(timezone.utc):raise ValueError('Aware nonfuture cutoff required')
    cutoff=cutoff.astimezone(timezone.utc)
    with engine.connect() as connection:
        portfolio=get(connection,portfolio_id,owner);rows=transactions(connection,portfolio_id,cutoff)
        ledger=book([r['payload'] for r in rows]);last=closed_session(cutoff)
        for position in ledger['positions']:
            candidates=connection.execute(select(StockPrice.date,StockPrice.close,StockObservation.observed_at).outerjoin(StockObservation,
                (StockObservation.ticker==StockPrice.ticker)&(StockObservation.date==StockPrice.date)).where(StockPrice.ticker==position['ticker'],
                StockPrice.date<=datetime.combine(last,datetime.max.time())).order_by(StockPrice.date.desc()).limit(1500 if market_mode=='strict' else 1)).mappings().all()
            price=next(iter(eligible(candidates,market_mode,cutoff)),None)
            value=Decimal(str(price['close'])) if portfolio['currency']=='USD' and price and math.isfinite(price['close']) and price['close']>0 else None
            position.update(price=value,price_date=price['date'].date().isoformat() if value is not None else None,
                observed_at=utc(price['observed_at']).isoformat() if price and price['observed_at'] else None,
                price_session_status=('completed' if utc(price['observed_at'])>=session_bounds(price['date'].date().isoformat())[1] else 'provisional') if price and price['observed_at'] else 'unknown',
                market_value=position['quantity']*value if value is not None else None,
                unrealized_pnl=position['quantity']*value-position['cost_basis'] if value is not None else None,
                stale=price['date'].date()<last if price else True,sector='unknown')
    complete=all(p['market_value'] is not None for p in ledger['positions'])
    total=ledger['cash']+sum((p['market_value'] for p in ledger['positions']),ZERO) if complete else None
    for position in ledger['positions']:position['weight']=position['market_value']/total if total and position['market_value'] is not None else None
    return {'market_policy':policy(market_mode,cutoff),'portfolio':portfolio,'analysis_cutoff':cutoff.isoformat(),'methodology_version':VERSION,
        'snapshot_id':digest([VERSION,policy(market_mode,cutoff),portfolio,[(r['id'],r['fingerprint']) for r in rows],ledger]),
        'status':'indicative' if complete else 'incomplete_prices',**ledger,'total_value':total,
        'corporate_actions_status':'unverified; no complete automatic action history is stored',
        'investment_gain':total-ledger['net_contributions'] if total is not None else None,
        'limitations':['FIFO cost basis includes buy fees; sell fees reduce realized proceeds. Investment accounting, not tax reporting.',
            'Append-only user ledger; no edits/deletes. Backdated entries replay and must remain valid at every step.',
            'Stored Yahoo close history is revised/split-adjusted. Corporate-action coverage is incomplete; manual splits adjust shares/basis only.',
            policy(market_mode,cutoff)['notice']+' Currently entered transactions do not reconstruct a vintage ledger.',
            'Latest available closed prices can be stale; missing prices make portfolio totals unavailable. No FX conversion.']}


def snapshot(engine,portfolio_id,*,cutoff=None,owner=OWNER,market_mode='retrospective'):
    with localcontext() as context:
        context.prec=60
        return _snapshot(engine,portfolio_id,cutoff=cutoff,owner=owner,market_mode=market_mode)
