"""Bounded exact cosine/FTS retrieval with shared pre-ranking eligibility and RRF."""
from datetime import date, datetime, timezone
from hashlib import sha256
import math
import re
from time import perf_counter
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from sqlalchemy import text, select
from backend.filings import storage, indexing
from backend.filings.embeddings import EmbeddingUnavailable


class SearchSpec(BaseModel):
    model_config = ConfigDict(extra='forbid')
    query: str = Field(min_length=1,max_length=2000)
    companies: list[Annotated[str,StringConstraints(pattern=r'^[A-Z]{1,5}(?:-[A-Z])?$')]] = Field(min_length=1,max_length=4)
    strategy: Literal['keyword','semantic','hybrid'] = 'hybrid'
    forms: list[Literal['10-K','10-K/A','10-Q','10-Q/A']] = Field(default_factory=lambda:['10-K','10-K/A','10-Q','10-Q/A'],min_length=1,max_length=4)
    sections: list[Annotated[str,StringConstraints(min_length=1,max_length=12)]] = Field(default_factory=list,max_length=12)
    cik: str | None = Field(default=None,pattern=r'^\d{10}$')
    report_start: date | None = None
    top_k: int = Field(default=5,ge=1,le=10)
    candidates: int = Field(default=40,ge=10,le=100)
    rrf_k: int = Field(default=60,ge=1,le=100)
    preserve_filings: bool = False

    @field_validator('query')
    @classmethod
    def not_blank(cls,value):
        if not value.strip():
            raise ValueError('Query cannot be blank')
        return value.strip()


def fuse(branches, *, top_k, rrf_k=60, preserve_filings=False):
    """Stable rank fusion and overlap suppression. Scores are relevance, not confidence."""
    candidates = {}
    for name,rows in branches.items():
        for rank,row in enumerate(rows,1):
            candidate = candidates.setdefault(row['id'],{**row,'branch_ranks':{},'branch_scores':{},'rrf_score':0.0})
            candidate['branch_ranks'][name] = rank
            candidate['branch_scores'][name] = row['score']
            candidate['rrf_score'] += 1/(rrf_k+rank)
    ordered = sorted(candidates.values(),key=lambda row:(-row['rrf_score'],row['id']))
    selected,duplicates = [],0
    for row in ordered:
        duplicate = False
        for prior in selected:
            same_text = row['ticker']==prior['ticker'] and row['normalized_text']==prior['normalized_text'] and (
                not preserve_filings or row['document_id']==prior['document_id'])
            overlap = max(0,min(row['end_offset'],prior['end_offset'])-max(row['start_offset'],prior['start_offset']))
            shared = row['document_id']==prior['document_id'] and overlap/max(1,min(row['end_offset']-row['start_offset'],prior['end_offset']-prior['start_offset']))>.6
            if same_text or shared:
                duplicate = True
                duplicates += 1
                break
        if not duplicate:
            selected.append(row)
    return selected[:top_k], duplicates


def search(engine, spec, *, authorized_companies, cutoff, corpus_version, embedder=None,
           schema='financial_rag', corpus_schema='sec_corpus'):
    """Caller owns authorization/cutoff/snapshot; query cannot override them.

    Models/tools must pass the request's original values here, never model-selected
    alternatives. This service does not call SEC/LLMs or create/index any data.
    """
    started = perf_counter()
    spec = SearchSpec.model_validate(spec)
    if len(set(spec.companies)) != len(spec.companies) or not set(spec.companies)<=set(authorized_companies):
        raise ValueError('Filing companies exceed authorized scope')
    if cutoff.tzinfo is None or cutoff>datetime.now(timezone.utc):
        raise ValueError('Aware nonfuture historical cutoff required')
    schema = indexing.infrastructure.schema_name(schema)
    corpus_schema = indexing.infrastructure.schema_name(corpus_schema)
    diagnostics = {'methodology':indexing.RETRIEVAL_VERSION,'strategy':spec.strategy,'candidate_limit':spec.candidates,
        'rrf_k':spec.rrf_k,'score_meaning':'Relevance ranking only; not probabilities or investment confidence',
        'embedding_ms':0.0,'branch_counts':{}}
    # Natural-language FTS uses disjunction, so an absent question word does not
    # eliminate a relevant financial passage. Tokens remain parameter data and
    # quoted websearch terms, never SQL or unrestricted tsquery syntax.
    lexical_query = ' OR '.join('"'+term+'"' for term in re.findall(r"[A-Za-z0-9]+(?:['-][A-Za-z0-9]+)*",spec.query))
    diagnostics['lexical_query_method'] = 'English normalized query terms with OR; ts_rank_cd ranking'
    def result(status,reason='',passages=None):
        return {'status':status,'reason':reason,'corpus_version':corpus_version,'model_version':snapshot['model_id'] if snapshot else None,
            'cutoff':cutoff.isoformat(),'passages':passages or [],'diagnostics':{**diagnostics,'elapsed_ms':(perf_counter()-started)*1000}}
    snapshot = None
    with engine.begin() as connection:
        # Bounded server work, independently of any LLM/provider budget.
        connection.execute(text("SET LOCAL statement_timeout='3000ms'"))
        expected = indexing.verify(connection,schema,corpus_schema)
        snapshots = expected['corpus_versions']
        snapshot = connection.execute(select(snapshots).where(snapshots.c.id==corpus_version)).mappings().first()
        if not snapshot or not snapshot['complete'] or snapshot['retrieval_version']!=indexing.RETRIEVAL_VERSION:
            return result('unavailable','Requested immutable corpus snapshot unavailable or incompatible')
        vector = None
        if spec.strategy in ('semantic','hybrid'):
            if embedder is None or embedder.version!=snapshot['model_id']:
                return result('unavailable','Matching local embedding model unavailable; no silent retrieval downgrade')
            stamp = perf_counter()
            try:
                vector = indexing.vector_literal(embedder.encode([spec.query],query=True)[0])
            except (ValueError, EmbeddingUnavailable):
                return result('unavailable','Query exceeds local model limits or embedding is incompatible')
            diagnostics['embedding_ms'] = (perf_counter()-stamp)*1000
        quote = connection.dialect.identifier_preparer.quote_schema
        app = quote(connection.scalar(text('SELECT current_schema()')))
        base = f'''WITH eligible AS MATERIALIZED (
            SELECT c.*,d.ticker,d.cik,d.accession,d.form,d.accepted_at,d.source_url,d.raw_hash,d.source_hash,d.parser_version,
                s.heading AS section_heading,s.item AS section_item,s.ambiguous AS section_ambiguous,
                f.filed,f.report_date,
                substring(d.source_text from c.start_offset+1 for c.end_offset-c.start_offset) AS source_excerpt
            FROM "{corpus_schema}".sec_document_chunks c
            JOIN "{corpus_schema}".sec_documents d ON d.id=c.document_id
            JOIN "{corpus_schema}".sec_document_sections s ON s.id=c.section_id
            JOIN {app}.financial_filings f ON f.id=d.filing_id
            JOIN "{schema}".corpus_members m ON m.chunk_id=c.id AND m.corpus_id=:corpus
            WHERE d.ticker=ANY(CAST(:companies AS text[])) AND d.form=ANY(CAST(:forms AS text[]))
                AND d.accepted_at IS NOT NULL AND d.accepted_at<=:cutoff
                AND (CAST(:cik AS text) IS NULL OR d.cik=CAST(:cik AS text))
                AND (:section_empty OR s.item=ANY(CAST(:sections AS text[])))
                AND (:report_empty OR f.report_date>=CAST(:report_start AS date))
        ) '''
        parameters = {'corpus':corpus_version,'companies':spec.companies,'forms':spec.forms,'cutoff':cutoff,
            'cik':spec.cik,'section_empty':not spec.sections,'sections':spec.sections,'query':lexical_query,
            'limit':spec.candidates,'vector':vector,'model':snapshot['model_id'],
            'report_empty':spec.report_start is None,'report_start':spec.report_start}
        branches = {}
        if spec.strategy in ('keyword','hybrid'):
            rows = connection.execute(text(base+f'''
                SELECT e.*,ts_rank_cd(x.search_text,websearch_to_tsquery('english',:query)) AS score
                FROM eligible e JOIN "{schema}".sec_chunk_lexical x ON x.chunk_id=e.id
                WHERE x.search_text@@websearch_to_tsquery('english',:query)
                ORDER BY score DESC,e.id LIMIT :limit'''),parameters).mappings().all()
            branches['keyword'] = [dict(row) for row in rows]
        if spec.strategy in ('semantic','hybrid'):
            rows = connection.execute(text(base+f'''
                SELECT e.*,1-(v.embedding OPERATOR(public.<=>) CAST(:vector AS public.vector)) AS score
                FROM eligible e JOIN "{schema}".sec_chunk_embeddings v ON v.chunk_id=e.id AND v.model_id=:model
                WHERE v.content_hash=e.content_hash
                ORDER BY v.embedding OPERATOR(public.<=>) CAST(:vector AS public.vector),e.id LIMIT :limit'''),parameters).mappings().all()
            branches['semantic'] = [dict(row) for row in rows]
        for name,rows in branches.items():
            diagnostics['branch_counts'][name] = len(rows)
            for row in rows:
                if row['source_excerpt']!=row['original_text'] or sha256(row['original_text'].encode()).hexdigest()!=row['content_hash']:
                    return result('unavailable','Exact filing excerpt integrity check failed')
                if not math.isfinite(row['score']):
                    return result('unavailable','Invalid retrieval score')
        passages,duplicates = fuse(branches,top_k=spec.top_k,rrf_k=spec.rrf_k,preserve_filings=spec.preserve_filings)
        diagnostics['suppressed_duplicates'] = duplicates
        # Keep only bounded excerpts and provenance, not immutable whole documents.
        for row in passages:
            row.pop('source_excerpt',None)
            row.pop('score',None)  # Scores are explicitly named per retrieval branch.
            row['evidence_id'] = 'filing:'+row['id']
            row['source_kind'] = 'filing_passage_uninterpreted'
            for key in ('accepted_at','filed','report_date'):
                if row[key] is not None:
                    row[key] = row[key].isoformat()
        return result('ok' if passages else 'empty','' if passages else 'No eligible matching passages',passages)
