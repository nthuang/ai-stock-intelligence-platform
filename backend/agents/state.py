"""Serializable contracts: observable execution state, never private reasoning."""
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, JsonValue, field_validator, model_validator
from backend.schemas import AskRequest
from backend.valuation_schemas import DCFRequest
from backend.sentiment.inference import MODEL_VERSION as SENTIMENT_MODEL_VERSION

Domain = Literal['technical', 'fundamental', 'risk', 'news']


class Contract(BaseModel):
    model_config = ConfigDict(extra='forbid', validate_assignment=True)


class ResearchRequest(AskRequest):
    model_config = ConfigDict(extra='forbid', validate_assignment=True)
    companies: list[str] = Field(default_factory=list, max_length=4)
    domains: list[Domain] = Field(default_factory=list, max_length=4)
    mode: Literal['learning', 'research'] = 'research'
    valuation: DCFRequest | None = None
    technical_demo: bool = False
    sentiment_demo: bool = False
    sentiment_model_version: str=Field(default=SENTIMENT_MODEL_VERSION,pattern='^[0-9a-f]{64}$')

    @model_validator(mode='after')
    def valuation_scope(self):
        if self.technical_demo and self.market_mode=='strict':
            raise ValueError('Synthetic prices have no recorded observation times')
        if self.sentiment is not None:raise ValueError('Use /ask for typed sentiment statistics; research uses its explicit company scope')
        if self.sentiment_demo:
            import os
            if os.getenv('DATA_MODE')!='demo' or self.companies!=['DEMO']:
                raise ValueError('Synthetic sentiment research requires DEMO alone in offline mode')
        if self.screening is not None:
            raise ValueError('Run request-owned screening through /ask or /screening/search, then select up to four explicit companies for research')
        if self.technical_demo:
            import os
            if os.getenv('DATA_MODE') != 'demo' or self.companies != ['DEMO']:
                raise ValueError('Synthetic technical research requires DEMO alone in offline mode')
        if self.valuation is not None:
            if len(self.companies)!=1 or self.cutoff!=self.valuation.valuation_date:
                raise ValueError('Valuation research requires one explicit company and cutoff equal to the valuation date')
            if self.domains and 'fundamental' not in self.domains:
                raise ValueError('Valuation requires the Fundamental domain')
        return self

    @field_validator('question')
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError('question must not be blank')
        return value.strip()

    @field_validator('companies')
    @classmethod
    def symbols(cls, values):
        import re
        result = [v.strip().upper() for v in values]
        if any(not re.fullmatch(r'[A-Z]{1,5}(?:-[A-Z])?', v) for v in result):
            raise ValueError('Invalid company symbol')
        if len(set(result)) != len(result):
            raise ValueError('Duplicate companies')
        return result

    @field_validator('domains')
    @classmethod
    def unique_domains(cls, values):
        if len(set(values)) != len(values):
            raise ValueError('Duplicate domains')
        return values


class Plan(Contract):
    route: Literal['direct', 'workflow', 'clarification']
    companies: list[str] = Field(default_factory=list, max_length=4)
    domains: list[Domain] = Field(default_factory=list, max_length=4)
    objective: str
    reason: str


class Limits(Contract):
    steps: int = Field(default=16, ge=1, le=32)
    tool_calls: int = Field(default=12, ge=0, le=12)
    calls_per_domain: int = Field(default=3, ge=0, le=3)
    llm_calls: int = Field(default=0, ge=0, le=6)
    news_calls: int = Field(default=8, ge=0, le=8)
    agent_seconds: float = Field(default=25, gt=0, le=60)
    seconds: float = Field(default=30, gt=0, le=120)


class Usage(Contract):
    steps: int = 0
    tool_calls: int = 0
    llm_calls: int = 0
    news_calls: int = 0
    tokens: int = 0
    per_domain: dict[Domain, int] = Field(default_factory=dict)


class ToolResult(Contract):
    name: str
    domain: Domain
    status: Literal['ok', 'unavailable', 'error', 'limited']
    data: dict[str, JsonValue] = Field(default_factory=dict)
    message: str = ''
    cached: bool = False


class ExecutionEvent(Contract):
    domain: Domain
    action: str
    status: str
    elapsed_ms: float


class ResearchState(Contract):
    research_id: str = Field(default_factory=lambda: str(uuid4()))
    request: ResearchRequest
    plan: Plan
    analysis_cutoff: datetime
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    status: Literal['completed', 'partial', 'unavailable', 'clarification', 'direct'] = 'unavailable'
    results: list[ToolResult] = Field(default_factory=list)
    events: list[ExecutionEvent] = Field(default_factory=list)
    usage: Usage = Field(default_factory=Usage)
    limits: Limits
    direct_answer: dict[str, JsonValue] | None = None
    warnings: list[str] = Field(default_factory=list)
    elapsed_ms: float = 0
    evidence: list['Evidence'] = Field(default_factory=list)
    analysts: list['AnalystResult'] = Field(default_factory=list)
    report: dict[str, JsonValue] = Field(default_factory=dict)
    cache_hit: bool = False
    generation_mode: str = 'deterministic_fallback'
    lifecycle: Literal['completed','interrupted'] = 'completed'
    filing_snapshot: dict[str, JsonValue] = Field(default_factory=dict)


class Evidence(Contract):
    id: str
    domain: Domain
    company: str
    metric: str
    value: float | str | None
    unit: str
    period: str
    kind: Literal['calculated', 'reported_financial', 'reported_news', 'hypothetical', 'filing_disclosure'] = 'calculated'
    available: bool
    reason: str = ''
    provenance: dict[str, JsonValue] = Field(default_factory=dict)
    definition: str = ''


class Finding(Contract):
    id: str
    domain: Domain
    company: str
    evidence_ids: list[str]
    interpretation: str
    text: str
    origin: Literal['groq', 'deterministic_fallback']
    category: Literal['fact', 'interpretation', 'hypothesis', 'quotation'] = 'interpretation'


class AnalystResult(Contract):
    domain: Domain
    status: Literal['completed', 'fallback', 'partial', 'unavailable']
    findings: list[Finding] = Field(default_factory=list)
    rejected: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


ResearchState.model_rebuild()
