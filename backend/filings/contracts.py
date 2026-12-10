"""Serializable exact canonical-excerpt provenance, separate from interpretation."""
from datetime import datetime
from hashlib import sha256
from pydantic import BaseModel,ConfigDict,Field,model_validator


class FilingPassage(BaseModel):
    model_config=ConfigDict(extra='ignore')
    evidence_id: str = Field(pattern=r'^filing:[0-9a-f]{64}$')
    ticker: str
    cik: str
    accession: str
    form: str
    filed: str
    accepted_at: datetime
    report_date: str | None = None
    section_heading: str | None = None
    original_text: str = Field(min_length=1,max_length=8000)
    source_url: str | None = None
    start_offset: int = Field(ge=0)
    end_offset: int = Field(gt=0)
    raw_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    source_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    content_hash: str = Field(pattern=r'^[0-9a-f]{64}$')
    document_id: str
    parser_version: str
    chunking_version: str
    tokenizer_version: str
    corpus_version: str
    model_version: str
    retrieval_version: str
    synthetic: bool = False
    branch_ranks: dict[str,int] = Field(default_factory=dict)
    branch_scores: dict[str,float] = Field(default_factory=dict)
    rrf_score: float | None = None

    @model_validator(mode='after')
    def integrity(self):
        if self.accepted_at.tzinfo is None or self.end_offset-self.start_offset!=len(self.original_text):
            raise ValueError('Invalid canonical source offsets or acceptance time')
        if sha256(self.original_text.encode()).hexdigest()!=self.content_hash:
            raise ValueError('Exact excerpt hash differs')
        if self.synthetic:
            if self.source_url is not None:raise ValueError('Synthetic filings must not link to purported SEC sources')
        else:
            from backend.filings.ingestion import primary_url
            if not self.source_url or primary_url(self.cik,self.accession,self.source_url.rsplit('/',1)[-1])!=self.source_url:
                raise ValueError('SEC source identity mismatch')
        return self
