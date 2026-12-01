from sqlalchemy import Column, DateTime, Float, Integer, String, UniqueConstraint, JSON, Boolean
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class WatchlistEntry(Base):
    __tablename__ = 'watchlist'
    ticker = Column(String(8), primary_key=True)
    name = Column(String(160), nullable=False)
    active = Column(Boolean, nullable=False, default=True)


class StockPrice(Base):
    __tablename__ = "stock_prices"

    id = Column(Integer, primary_key=True, index=True)
    date = Column(DateTime, nullable=False, index=True)
    ticker = Column(String, nullable=False, index=True)
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(Float, nullable=False)
    daily_return_pct = Column(Float, nullable=True)
    ma_7 = Column(Float, nullable=True)
    ma_30 = Column(Float, nullable=True)
    volatility_7 = Column(Float, nullable=True)
    signal = Column(String, nullable=True)

    __table_args__ = (
        UniqueConstraint("date", "ticker", name="uq_stock_date_ticker"),
    )


class NewsCache(Base):
    __tablename__ = "news_cache"
    key = Column(String(64), primary_key=True)
    payload = Column(JSON, nullable=False)
    expires_at = Column(Float, nullable=False)


class StockObservation(Base):
    """Fetch-start boundary committed atomically with prices; not an exchange tick time."""
    __tablename__ = 'stock_observations'
    date = Column(DateTime, primary_key=True)
    ticker = Column(String, primary_key=True)
    observed_at = Column(DateTime(timezone=True), nullable=False)


class NewsUsage(Base):
    __tablename__ = "news_usage"
    period = Column(String(16), primary_key=True)
    searches = Column(Integer, nullable=False, default=0)


class ResearchCache(Base):
    __tablename__ = "research_cache"
    key = Column(String(64), primary_key=True)
    payload = Column(JSON, nullable=False)
    expires_at = Column(Float, nullable=False)


class AlertDelivery(Base):
    __tablename__ = "alert_deliveries"
    key = Column(String(64), primary_key=True)
    token = Column(String(64), nullable=False)
    status = Column(String(16), nullable=False)
    expires_at = Column(Float, nullable=False)


class PriceHistoryState(Base):
    """Additive table: bounded backfill state committed in the price transaction."""
    __tablename__ = 'price_history_state'
    ticker = Column(String, primary_key=True)
    backfilled_at = Column(DateTime(timezone=True), nullable=False)
    coverage_start = Column(DateTime, nullable=False)
