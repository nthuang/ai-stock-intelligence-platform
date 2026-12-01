"""Frozen revision 2: normalized, version-preserving financial observations."""
from sqlalchemy import Column, DateTime, Float, Integer, String, UniqueConstraint, JSON, Boolean, Numeric, Date, Index
from sqlalchemy.orm import declarative_base
Base = declarative_base()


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
