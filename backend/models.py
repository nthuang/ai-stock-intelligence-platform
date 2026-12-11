from sqlalchemy import Column, DateTime, Float, Integer, String, UniqueConstraint, JSON, Boolean, Numeric, Date, Index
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


class FinancialCompany(Base):
    __tablename__ = 'financial_companies'
    ticker = Column(String(12), primary_key=True)
    cik = Column(String(10), nullable=False)
    name = Column(String(240), nullable=False)
    sic = Column(String(8), nullable=True)
    provider = Column(String(24), nullable=False)
    retrieved_at = Column(DateTime(timezone=True), nullable=False)
    synthetic = Column(Boolean, nullable=False, default=False)


class FinancialObservation(Base):
    __tablename__ = 'financial_observations'
    id = Column(String(64), primary_key=True)
    ticker = Column(String(12), nullable=False, index=True)
    provider = Column(String(24), nullable=False)
    concept = Column(String(64), nullable=False)
    taxonomy = Column(String(24), nullable=False)
    tag = Column(String(160), nullable=False)
    unit = Column(String(32), nullable=False)
    value = Column(Numeric(32, 8), nullable=False)
    start = Column(Date, nullable=True)
    end = Column(Date, nullable=False)
    period_kind = Column(String(16), nullable=False)
    fiscal_year = Column(Integer, nullable=True)
    fiscal_period = Column(String(8), nullable=True)
    accession = Column(String(24), nullable=False)
    form = Column(String(12), nullable=False)
    filed = Column(Date, nullable=False)
    available_at = Column(DateTime(timezone=True), nullable=False, index=True)
    accepted_at = Column(DateTime(timezone=True), nullable=True)
    retrieved_at = Column(DateTime(timezone=True), nullable=False)
    source_url = Column(String(512), nullable=False)
    synthetic = Column(Boolean, nullable=False, default=False)
    __table_args__ = (Index('ix_financial_lookup', 'ticker', 'concept', 'end', 'available_at'),)


class FinancialFiling(Base):
    __tablename__ = 'financial_filings'
    id = Column(String(64), primary_key=True)
    ticker = Column(String(12), nullable=False, index=True)
    accession = Column(String(24), nullable=False)
    form = Column(String(12), nullable=False)
    filed = Column(Date, nullable=False)
    accepted_at = Column(DateTime(timezone=True), nullable=True)
    report_date = Column(Date, nullable=True)
    source_url = Column(String(512), nullable=False)
    retrieved_at = Column(DateTime(timezone=True), nullable=False)
    __table_args__ = (UniqueConstraint('ticker', 'accession', name='uq_financial_filing'),)


class FinancialCache(Base):
    __tablename__ = 'financial_provider_cache'
    key = Column(String(64), primary_key=True)
    payload = Column(JSON, nullable=False)
    expires_at = Column(Float, nullable=False)


class FinancialRefresh(Base):
    __tablename__ = 'financial_refresh'
    ticker = Column(String(12), primary_key=True)
    last_success = Column(DateTime(timezone=True), nullable=True)
    last_attempt = Column(DateTime(timezone=True), nullable=False)
    next_attempt = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(32), nullable=False)
    error = Column(String(160), nullable=True)


class FinancialBudget(Base):
    __tablename__ = 'financial_provider_budget'
    key = Column(String(32), primary_key=True)
    requests = Column(Integer, nullable=False)
    last_request = Column(Float, nullable=False)


# Revision 3 contracts are shared immutable definitions; include their tables in
# runtime metadata so fresh test databases match the verified frozen schema.
from backend.migrations.v003_news import NewsObservation,NewsSentiment
for _news_table in (NewsObservation.__table__,NewsSentiment.__table__):
    _news_table.to_metadata(Base.metadata)

from backend.migrations.v004_portfolios import Portfolio,PortfolioTransaction
for _portfolio_table in (Portfolio.__table__,PortfolioTransaction.__table__):
    _portfolio_table.to_metadata(Base.metadata)
