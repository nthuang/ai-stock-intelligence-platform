"""Independent fictional public application data. Historical CSVs are never read."""
from datetime import datetime, timezone
import os
import numpy as np
import pandas as pd
from sqlalchemy import select,func
from backend.models import NewsObservation,NewsSentiment,Base,StockPrice,StockObservation,WatchlistEntry,FinancialCache,FinancialCompany,FinancialObservation,Portfolio,PortfolioTransaction
from backend.news_cache import digest

VERSION='fictional-public-v1'
COMPANIES={'DEMO':'DEMO Learning Company — fictional','DEMOL':'DEMOL Logistics — fictional','EDUCO':'EDUCO Learning Systems — fictional'}
BENCHMARKS={'DEMO_BENCH':'Fictional broad-market benchmark','EDU_BENCH':'Fictional learning-sector benchmark'}
KEY=digest(VERSION)


def active():return os.getenv('DEPLOYMENT_MODE')=='public_demo'


def frames():
    from backend.technical_demo import frame
    base=frame();x=np.arange(len(base),dtype=float)
    for index,ticker in enumerate([*COMPANIES,*BENCHMARKS]):
        # Analytic functions, no observations from actual issuers. DEMO reuses
        # its original independently generated fixture for cross-workspace parity.
        values=base.copy() if index==0 else pd.DataFrame({
            'close':65+index*17+(.025+index*.006)*x+(3+index)*np.sin(x/(7+index)+index)+1.2*np.cos(x/2.7),
            'volume':700000+index*90000+100000*np.sin(x/(5+index))},index=base.index)
        if index:
            values['open']=values.close-.35*np.cos(x+index)
            values['high']=values[['open','close']].max(axis=1)+1.1
            values['low']=values[['open','close']].min(axis=1)-1.1
        values=values.reset_index().rename(columns={'index':'Date',**{k:k.title() for k in ('open','high','low','close','volume')}})
        values['Ticker']=ticker
        yield values


def verify(engine):
    if os.getenv('DATA_MODE')!='demo':raise RuntimeError('Public data requires offline mode')
    allowed=set(COMPANIES)|set(BENCHMARKS)
    with engine.connect() as connection:
        marker=connection.scalar(select(FinancialCache.payload).where(FinancialCache.key==KEY))
        symbols=set(connection.execute(select(StockPrice.ticker).distinct()).scalars())
        watched=set(connection.execute(select(WatchlistEntry.ticker)).scalars())
        invalid=connection.scalar(select(func.count()).select_from(FinancialCompany).where(
            (FinancialCompany.synthetic.is_(False))|(~FinancialCompany.ticker.in_(COMPANIES))))
        invalid+=connection.scalar(select(func.count()).select_from(FinancialObservation).where(
            (FinancialObservation.synthetic.is_(False))|(~FinancialObservation.ticker.in_(COMPANIES))))
        for table in (NewsObservation, NewsSentiment):
            invalid += connection.scalar(select(func.count()).select_from(table).where(table.synthetic.is_not(True)))
        invalid += connection.scalar(select(func.count()).select_from(NewsObservation).where(
            (NewsObservation.ticker != 'DEMO') | (~NewsObservation.canonical_url.startswith('https://example.invalid/fictional/'))))
        private=sum(connection.scalar(select(func.count()).select_from(t)) for t in (Portfolio,PortfolioTransaction))
        if marker!={'version':VERSION} or symbols!=allowed or watched!=set(COMPANIES) or invalid or private:
            raise RuntimeError('Public demo requires an isolated verified fictional database; existing data was not sanitized')
        # Verify actual values too: a renamed real historical series is not accepted.
        from scripts.fetch_data import add_indicators,prepare_db_dataframe
        for frame in frames():
            expected=prepare_db_dataframe(add_indicators(frame))
            actual=connection.execute(select(StockPrice.date,StockPrice.close,StockPrice.open,StockPrice.high,StockPrice.low,StockPrice.volume)
                .where(StockPrice.ticker==frame.Ticker.iloc[0]).order_by(StockPrice.date)).mappings().all()
            if len(actual)!=len(expected):raise RuntimeError('Fictional market history changed')
            for stored,wanted in zip(actual,expected.to_dict('records')):
                if stored['date']!=wanted['date'] or any(abs(float(stored[k])-float(wanted[k]))>1e-8 for k in ('open','high','low','close','volume')):
                    raise RuntimeError('Fictional market history changed')


def seed(engine):
    if os.getenv('DATA_MODE')!='demo':raise RuntimeError('Public seeding requires offline mode')
    with engine.connect() as connection:
        marker=connection.scalar(select(FinancialCache.payload).where(FinancialCache.key==KEY))
        if marker:verify(engine);return
        if any(connection.scalar(select(func.count()).select_from(table)) for table in Base.metadata.sorted_tables):
            raise RuntimeError('Refusing to seed a nonempty database; create a NEW isolated public database')
    from scripts.fetch_data import add_indicators,prepare_db_dataframe
    from backend.financial_demo import fixture
    from backend.financial_ingestion import persist
    from decimal import Decimal
    with engine.begin() as connection:
        connection.execute(WatchlistEntry.__table__.insert(),[{'ticker':t,'name':n,'active':True} for t,n in COMPANIES.items()])
        for frame in frames():
            prepared=prepare_db_dataframe(add_indicators(frame))
            connection.execute(StockPrice.__table__.insert(),prepared.astype(object).where(pd.notna(prepared),None).to_dict('records'))
        for index,(ticker,name) in enumerate(COMPANIES.items()):
            company,filings,rows=fixture();company.update(ticker=ticker,name=name,cik=f'{index:010d}')
            scale=Decimal(1)+Decimal(index)/2
            for row in rows:
                row.update(ticker=ticker,id=digest([VERSION,ticker,row['id']]))
                if row['concept']!='shares_outstanding':row['value']*=scale
            persist(connection,company,filings,rows)
        connection.execute(FinancialCache.__table__.insert(),{'key':KEY,'payload':{'version':VERSION},'expires_at':253402300799.})
    from backend.sentiment.demo import seed as sentiment
    sentiment(engine)
    verify(engine)
