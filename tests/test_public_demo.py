from datetime import datetime
import pytest
from sqlalchemy import create_engine,select
from backend.models import Base,StockPrice,WatchlistEntry
from backend import public_demo


@pytest.fixture
def database(monkeypatch):
    monkeypatch.setenv('DATA_MODE','demo');monkeypatch.setenv('DEPLOYMENT_MODE','public_demo')
    engine=create_engine('sqlite://');Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


def test_fictional_seed_complete_reproducible_and_independent(database):
    public_demo.seed(database);public_demo.verify(database);public_demo.seed(database)
    with database.connect() as connection:
        symbols=set(connection.execute(select(StockPrice.ticker).distinct()).scalars())
        assert symbols==set(public_demo.COMPANIES)|set(public_demo.BENCHMARKS)
        assert set(connection.execute(select(WatchlistEntry.ticker)).scalars())==set(public_demo.COMPANIES)
    frames=list(public_demo.frames())
    assert all(len(frame)>600 for frame in frames)
    assert all((f.High>=f[['Open','Close']].max(axis=1)).all() and (f.Low<=f[['Open','Close']].min(axis=1)).all() for f in frames)
    assert frames[0].equals(list(public_demo.frames())[0])


def test_public_seed_refuses_existing_private_data(database):
    with database.begin() as connection:
        connection.execute(WatchlistEntry.__table__.insert(),{'ticker':'AAPL','name':'Existing private record','active':True})
    with pytest.raises(RuntimeError,match='nonempty'):public_demo.seed(database)
    with pytest.raises(RuntimeError,match='isolated'):public_demo.verify(database)
    with database.connect() as connection:assert connection.scalar(select(WatchlistEntry.ticker))=='AAPL'


def test_public_verification_rejects_renamed_or_changed_market_history(database):
    public_demo.seed(database)
    with database.begin() as connection:connection.execute(StockPrice.__table__.update().where(StockPrice.ticker=='DEMOL').values(close=123.))
    with pytest.raises(RuntimeError,match='history changed'):public_demo.verify(database)


def test_public_verification_refuses_nonfictional_news(database):
    from backend.models import NewsObservation
    public_demo.seed(database)
    with database.begin() as connection:
        assert connection.execute(NewsObservation.__table__.update().values(synthetic=False)).rowcount == 5
    with pytest.raises(RuntimeError, match='isolated'):
        public_demo.verify(database)


def test_public_portfolio_and_market_benchmark_use_identical_closes(database):
    from backend.portfolio_demo import database as portfolio_database
    example=portfolio_database()
    expected=next(f for f in public_demo.frames() if f.Ticker.iloc[0]=='DEMO_BENCH').set_index('Date').Close.to_dict()
    with example.connect() as connection:
        rows=connection.execute(select(StockPrice.date,StockPrice.close).where(StockPrice.ticker=='DEMO_BENCH')).all()
        assert len(rows)>100 and all(close==expected[day] for day,close in rows)
    example.dispose()
