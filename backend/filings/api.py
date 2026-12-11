"""Typed read-only filing API. No ingestion, indexing, downloads or LLM calls."""
from datetime import datetime,timezone
from typing import Annotated,Any
from fastapi import APIRouter,HTTPException,Query
from pydantic import BaseModel,ConfigDict,Field,StringConstraints
from backend.filings import service,retrieval
from backend.filings.contracts import FilingPassage

router=APIRouter(prefix='/filings',tags=['Financial filing research'])


class FilingResponse(BaseModel):
    status: str
    reason: str | None = None
    filings: list[dict[str,Any]] = Field(default_factory=list)
    passages: list[FilingPassage] = Field(default_factory=list)
    sections: list[dict[str,Any]] = Field(default_factory=list)
    alignments: list[dict[str,Any]] = Field(default_factory=list)
    snapshot: dict[str,Any] = Field(default_factory=dict)
    diagnostics: dict[str,Any] = Field(default_factory=dict)
    corpus_version: str | None = None
    model_version: str | None = None
    has_more: bool = False
    truncated: bool = False
    limitation: str | None = None
    cutoff: str | None = None


class FilingSearch(retrieval.SearchSpec):
    cutoff: datetime | None = None
    corpus_version: str | None = Field(default=None,max_length=64)


class FilingCompare(BaseModel):
    model_config=ConfigDict(extra='forbid')
    ticker: str = Field(pattern=r'^[A-Z]{1,5}(?:-[A-Z])?$')
    accessions: list[Annotated[str,StringConstraints(max_length=64)]] = Field(min_length=2,max_length=2)
    section: str | None = Field(default=None,max_length=160)
    cutoff: datetime | None = None
    corpus_version: str | None = Field(default=None,max_length=64)


def context(companies,cutoff,version=None):
    from backend.main import engine
    from backend import universe
    import os
    allowed=set(universe.names(engine))
    if os.getenv('DATA_MODE')=='demo':allowed.add('DEMO')
    moment=cutoff or datetime.now(timezone.utc)
    try:service.check_scope(companies,allowed,moment)
    except ValueError as exc:raise HTTPException(422,detail=str(exc)) from None
    return engine,moment,service.resolve(engine,version)


@router.get('/readiness')
def readiness():
    from backend.main import engine
    return service.pin(engine)


@router.post('/search',response_model=FilingResponse)
def search(request:FilingSearch):
    engine,cutoff,snapshot=context(request.companies,request.cutoff,request.corpus_version)
    result=service.search(engine,request.model_dump(exclude={'cutoff','corpus_version'}),authorized_companies=request.companies,cutoff=cutoff,snapshot=snapshot)
    return {**result,'snapshot':snapshot,'cutoff':cutoff.isoformat()}


@router.post('/compare',response_model=FilingResponse)
def compare(request:FilingCompare):
    engine,cutoff,snapshot=context([request.ticker],request.cutoff,request.corpus_version)
    try:return {**service.compare(engine,[request.ticker],cutoff,snapshot,request.accessions,section=request.section),'snapshot':snapshot}
    except ValueError as exc:raise HTTPException(422,detail=str(exc)) from None


@router.get('/evidence/{evidence_id}',response_model=FilingResponse)
def evidence(evidence_id:str,ticker:str,cutoff:datetime|None=None,corpus_version:str|None=Query(default=None,max_length=64)):
    if not __import__('re').fullmatch(r'filing:[0-9a-f]{64}',evidence_id):raise HTTPException(422,'Invalid filing evidence identity')
    engine,moment,snapshot=context([ticker],cutoff,corpus_version)
    try:found=service.rows(engine,[ticker],moment,snapshot,evidence_id=evidence_id,limit=1)
    except ValueError:found=[]
    return {'status':'ok' if found else 'unavailable','passages':found,'snapshot':snapshot}


@router.get('/{ticker}',response_model=FilingResponse)
def filings(ticker:str,cutoff:datetime|None=None,corpus_version:str|None=Query(default=None,max_length=64),
            limit:int=Query(default=20,ge=1,le=20),offset:int=Query(default=0,ge=0,le=1000)):
    from backend.public_demo import active,COMPANIES
    if active() and ticker not in COMPANIES:return {'status':'empty','reason':'Only fictional fixture companies are available'}
    engine,moment,snapshot=context([ticker],cutoff,corpus_version)
    return service.catalog(engine,ticker,moment,snapshot,limit=limit,offset=offset)


@router.get('/{ticker}/{accession}/sections',response_model=FilingResponse)
@router.get('/{ticker}/{accession}',response_model=FilingResponse)
def sections(ticker:str,accession:str,cutoff:datetime|None=None,corpus_version:str|None=Query(default=None,max_length=64),
             section:str|None=Query(default=None,max_length=160)):
    if len(accession)>64:raise HTTPException(422,'Accession exceeds bound')
    engine,moment,snapshot=context([ticker],cutoff,corpus_version)
    try:found=service.rows(engine,[ticker],moment,snapshot,accession=accession,section=section,limit=101)
    except ValueError:return {'status':'unavailable','reason':'Original filing source unavailable','snapshot':snapshot}
    sections={};bounded=[];characters=0
    for row in found:
        sections[row['section_id']]={'id':row['section_id'],'heading':row['section_heading'],'item':row.get('section_item')}
        if characters+len(row['original_text'])<=24000 and len(row['original_text'])<=8000:
            bounded.append(row);characters+=len(row['original_text'])
    available_sections=service.section_catalog(engine,ticker,moment,snapshot,accession)
    return {'status':'ok' if bounded else 'unavailable','sections':available_sections[:100],'passages':bounded,
        'snapshot':snapshot,'truncated':len(found)>=101 or len(bounded)<len(found) or len(available_sections)>100}
