"""Frozen revision 4: private single-owner portfolios and append-only decimal ledger."""
from sqlalchemy import Column,String,DateTime,JSON,Index,UniqueConstraint
from sqlalchemy.orm import declarative_base
Base=declarative_base()


class Portfolio(Base):
    __tablename__='portfolios'
    id=Column(String(36),primary_key=True)
    owner_id=Column(String(64),nullable=False,index=True)
    name=Column(String(120),nullable=False)
    currency=Column(String(3),nullable=False)
    created_at=Column(DateTime(timezone=True),nullable=False)
    settings=Column(JSON,nullable=False)


class PortfolioTransaction(Base):
    __tablename__='portfolio_transactions'
    id=Column(String(36),primary_key=True)
    portfolio_id=Column(String(36),nullable=False,index=True)
    idempotency_key=Column(String(80),nullable=False)
    fingerprint=Column(String(64),nullable=False)
    occurred_at=Column(DateTime(timezone=True),nullable=False)
    created_at=Column(DateTime(timezone=True),nullable=False)
    payload=Column(JSON,nullable=False)
    __table_args__=(UniqueConstraint('portfolio_id','idempotency_key',name='uq_portfolio_idempotency'),)
