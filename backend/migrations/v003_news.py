"""Frozen revision 3: immutable available news excerpts and versioned classifications."""
from sqlalchemy import Column,String,DateTime,JSON,Boolean,Index
from sqlalchemy.orm import declarative_base
Base=declarative_base()


class NewsObservation(Base):
    __tablename__='news_observations'
    id=Column(String(64),primary_key=True)
    ticker=Column(String(12),nullable=False)
    canonical_url=Column(String(1024),nullable=False)
    publisher=Column(String(240),nullable=False)
    title=Column(String(300),nullable=False)
    excerpt=Column(String(1500),nullable=False)
    companies=Column(JSON,nullable=False)
    published_at=Column(DateTime(timezone=True),nullable=False)
    first_observed_at=Column(DateTime(timezone=True),nullable=False)
    retrieved_at=Column(DateTime(timezone=True),nullable=False)
    content_hash=Column(String(64),nullable=False)
    event_group=Column(String(64),nullable=False)
    category=Column(String(32),nullable=False)
    provenance=Column(JSON,nullable=False)
    synthetic=Column(Boolean,nullable=False)
    __table_args__=(Index('ix_news_history','ticker','published_at','first_observed_at'),)


class NewsSentiment(Base):
    __tablename__='news_sentiments'
    id=Column(String(64),primary_key=True)
    observation_id=Column(String(64),nullable=False,index=True)
    model_version=Column(String(64),nullable=False)
    methodology_version=Column(String(64),nullable=False)
    analyzed_text=Column(String(1802),nullable=False)
    input_hash=Column(String(64),nullable=False)
    label=Column(String(16),nullable=False)
    scores=Column(JSON,nullable=False)
    truncated=Column(Boolean,nullable=False)
    classified_at=Column(DateTime(timezone=True),nullable=False)
    scope=Column(String(32),nullable=False)
    events=Column(JSON,nullable=False)
    synthetic=Column(Boolean,nullable=False)
