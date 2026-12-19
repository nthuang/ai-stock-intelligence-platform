"""Request-owned filing scope and immutable snapshot boundary for APIs and agents."""
from datetime import datetime,timezone
from threading import BoundedSemaphore,Lock
from hashlib import sha256
import os
import re
from pathlib import Path
from sqlalchemy import select,text
from backend.filings import demo,indexing,storage,retrieval
from backend.filings.embeddings import LocalEmbedder

QUALITATIVE=re.compile(r'business model|products? and services?|revenue drivers?|operating segments?|competitiv|supplier|supply.chain|customer concentration|management|strateg|capital allocation|capital expenditure|infrastructure|regulatory|geographic|disclosure|filings?|annual reports?|business risks?|intellectual property|business expansion|comprehensive',re.I)
PARAMETERS={'strategy':'hybrid','top_k':5,'candidates':40,'rrf_k':60,'context_characters':24000}
_model_lock=Lock()
_models={}
_retrieval_slots=BoundedSemaphore(2)


def schemas():
    return {'schema':os.getenv('FILING_INDEX_SCHEMA','financial_rag'),'corpus_schema':os.getenv('FILING_CORPUS_SCHEMA','sec_corpus')}


def pin_for_request(engine,request):
    if not QUALITATIVE.search(request.question):return {}
    if os.getenv('DATA_MODE')=='demo' and 'DEMO' not in request.companies and not re.search(r'\bDEMO\b',request.question,re.I):return {}
    return pin(engine)


def pin(engine):
    """Call once at request acceptance. Persist this result, including unavailable."""
    if os.getenv('DATA_MODE')=='demo':
        return dict(status='ok',adapter='synthetic_fixture',corpus_version=demo.VERSION,model_version=demo.MODEL,
            methodology=indexing.RETRIEVAL_VERSION,parameters=PARAMETERS)
    if os.getenv('FILING_RAG_ENABLED','false').lower()!='true':return {'status':'disabled','reason':'Financial filing RAG is disabled'}
    try:
        with engine.begin() as connection:
            connection.execute(text("SET LOCAL statement_timeout='3000ms'"))
            tables=indexing.verify(connection,**schemas())
            versions=tables['corpus_versions']
            row=connection.execute(select(versions).where(versions.c.complete.is_(True),
                versions.c.retrieval_version==indexing.RETRIEVAL_VERSION).order_by(versions.c.created_at.desc(),versions.c.id).limit(1)).mappings().first()
            if not row:return {'status':'unavailable','reason':'No compatible complete filing snapshot'}
            from backend.filings.embeddings import MODEL_VERSION
            assets=Path(os.getenv('FILING_MODEL_DIRECTORY',''))/'onnx'/'model.onnx'
            semantic='incompatible_model' if row['model_id']!=MODEL_VERSION else 'assets_present_unverified' if assets.is_file() else 'assets_missing'
            return dict(status='ok',adapter='postgres',corpus_version=row['id'],model_version=row['model_id'],
                methodology=indexing.RETRIEVAL_VERSION,parameters=PARAMETERS,readiness={'keyword':'ready','semantic':semantic,'hybrid':semantic},**schemas())
    except Exception:
        return {'status':'unavailable','reason':'Filing schema or index unavailable; explicit setup required'}


def resolve(engine,version=None):
    snapshot=pin(engine)
    if not version or snapshot.get('corpus_version')==version:return snapshot
    if snapshot.get('adapter')!='postgres':return {'status':'unavailable','reason':'Requested filing snapshot unavailable'}
    try:
        with engine.connect() as connection:
            table=indexing.tables(connection,snapshot['schema'],snapshot['corpus_schema'])['corpus_versions']
            row=connection.execute(select(table).where(table.c.id==version,table.c.complete.is_(True),
                table.c.retrieval_version==indexing.RETRIEVAL_VERSION)).mappings().first()
            if row:return {**snapshot,'corpus_version':row['id'],'model_version':row['model_id']}
    except Exception:pass
    return {'status':'unavailable','reason':'Requested filing snapshot unavailable'}


def catalog(engine,ticker,cutoff,snapshot,*,limit=20,offset=0):
    if snapshot.get('status')!='ok':return {'status':'unavailable','filings':[],'reason':snapshot.get('reason'),'snapshot':snapshot}
    if snapshot.get('adapter')=='synthetic_fixture':
        grouped={}
        for row in rows(engine,[ticker],cutoff,snapshot):
            grouped.setdefault(row['accession'],{key:row.get(key) for key in ('ticker','cik','accession','form','filed','accepted_at','report_date','source_url','synthetic')})
        all_rows=sorted(grouped.values(),key=lambda r:r['accepted_at'],reverse=True)
        found=all_rows[offset:offset+limit+1]
    else:
        schema=snapshot['schema'];corpus=snapshot['corpus_schema']
        indexing.infrastructure.schema_name(schema);indexing.infrastructure.schema_name(corpus)
        with engine.begin() as connection:
            connection.execute(text("SET LOCAL statement_timeout='3000ms'"))
            app=connection.dialect.identifier_preparer.quote_schema(connection.scalar(text('SELECT current_schema()')))
            found=[dict(row) for row in connection.execute(text(f'''SELECT DISTINCT d.id,d.ticker,d.cik,d.accession,d.form,d.accepted_at,
                f.filed,f.report_date,d.source_url FROM "{corpus}".sec_documents d
                JOIN {app}.financial_filings f ON f.id=d.filing_id JOIN "{corpus}".sec_document_chunks c ON c.document_id=d.id
                JOIN "{schema}".corpus_members m ON m.chunk_id=c.id AND m.corpus_id=:version
                WHERE d.ticker=:ticker AND d.accepted_at IS NOT NULL AND d.accepted_at<=:cutoff
                ORDER BY d.accepted_at DESC,d.id LIMIT :limit OFFSET :offset'''),
                {'version':snapshot['corpus_version'],'ticker':ticker,'cutoff':cutoff,'limit':limit+1,'offset':offset}).mappings()]
            for row in found:
                for key in ('accepted_at','filed','report_date'):
                    if row[key] is not None:row[key]=row[key].isoformat()
    return {'status':'ok' if found else 'empty','filings':[{**row,'amendment':row['form'].endswith('/A'),'index_status':'indexed'} for row in found[:limit]],
        'has_more':len(found)>limit,'snapshot':snapshot}


def embedder(directory):
    with _model_lock:
        if directory not in _models:
            model=LocalEmbedder(directory)
            _models.clear();_models[directory]=model
        return _models[directory]


def check_scope(companies,authorized,cutoff):
    if not companies or len(companies)>4 or len(companies)!=len(set(companies)) or not set(companies)<=set(authorized):
        raise ValueError('Filing companies exceed authorized scope')
    if cutoff.tzinfo is None or cutoff>datetime.now(timezone.utc):raise ValueError('Aware nonfuture cutoff required')


def rows(engine,companies,cutoff,snapshot,*,accession=None,section=None,evidence_id=None,limit=201):
    """All reads enforce pinned membership AND company/time eligibility in SQL."""
    if snapshot.get('status')!='ok':return []
    if snapshot.get('methodology')!=indexing.RETRIEVAL_VERSION:raise ValueError('Pinned retrieval methodology unavailable')
    if snapshot.get('adapter')=='synthetic_fixture':
        if os.getenv('DATA_MODE')!='demo' or snapshot.get('corpus_version')!=demo.VERSION:raise ValueError('Pinned fixture snapshot unavailable')
        result=demo.eligible(companies,cutoff)
    else:
        if os.getenv('DEPLOYMENT_MODE')=='public_demo':raise ValueError('Private filings unavailable in public demo')
        schema=snapshot['schema'];corpus=snapshot['corpus_schema']
        indexing.infrastructure.schema_name(schema);indexing.infrastructure.schema_name(corpus)
        with engine.begin() as connection:
            connection.execute(text("SET LOCAL statement_timeout='3000ms'"))
            tables=indexing.tables(connection,schema,corpus)
            version=connection.execute(select(tables['corpus_versions']).where(tables['corpus_versions'].c.id==snapshot['corpus_version'],
                tables['corpus_versions'].c.complete.is_(True))).mappings().first()
            if not version or version['model_id']!=snapshot['model_version'] or version['retrieval_version']!=snapshot['methodology']:
                raise ValueError('Original corpus or model snapshot unavailable')
            quote=connection.dialect.identifier_preparer.quote_schema
            app=quote(connection.scalar(text('SELECT current_schema()')))
            # Bound the eligible chunks first. Hash each multi-MB document
            # once per statement while retaining the same PostgreSQL snapshot.
            statement=f'''WITH eligible AS MATERIALIZED (
                SELECT c.*,d.ticker,d.cik,d.accession,d.form,d.accepted_at,d.source_url,d.raw_hash,d.source_hash,d.parser_version,
                s.heading AS section_heading,s.item AS section_item,f.filed,f.report_date
                FROM "{corpus}".sec_document_chunks c JOIN "{corpus}".sec_documents d ON d.id=c.document_id
                JOIN "{corpus}".sec_document_sections s ON s.id=c.section_id JOIN {app}.financial_filings f ON f.id=d.filing_id
                JOIN "{schema}".corpus_members m ON m.chunk_id=c.id AND m.corpus_id=:version
                WHERE d.ticker=ANY(CAST(:companies AS text[])) AND d.accepted_at IS NOT NULL AND d.accepted_at<=:cutoff
                AND length(c.original_text)<=8000
                AND d.form IN ('10-K','10-Q','10-K/A','10-Q/A')
                AND (CAST(:accession AS text) IS NULL OR d.accession=:accession)
                AND (CAST(:section AS text) IS NULL OR s.heading=:section OR s.item=:section OR s.id=:section)
                AND (CAST(:chunk AS text) IS NULL OR c.id=:chunk)
                ORDER BY d.accepted_at,d.accession,c.start_offset,c.id LIMIT :limit
            ), verified AS MATERIALIZED (
                SELECT d.id,d.source_text,encode(sha256(d.raw_html),'hex')=d.raw_hash
                    AND encode(sha256(convert_to(d.source_text,'UTF8')),'hex')=d.source_hash AS document_valid
                FROM "{corpus}".sec_documents d WHERE d.id IN (SELECT document_id FROM eligible)
            )
            SELECT e.*,v.document_valid,
                substring(v.source_text from e.start_offset+1 for e.end_offset-e.start_offset) AS canonical_excerpt
            FROM eligible e JOIN verified v ON v.id=e.document_id
            ORDER BY e.accepted_at,e.accession,e.start_offset,e.id'''
            result=[dict(row) for row in connection.execute(text(statement),{'version':snapshot['corpus_version'],'companies':companies,
                'cutoff':cutoff,'accession':accession,'section':section,'chunk':evidence_id.removeprefix('filing:') if evidence_id else None,
                'limit':limit}).mappings()]
            for row in result:
                if not row.pop('document_valid') or row.pop('canonical_excerpt')!=row['original_text']:
                    raise ValueError('Immutable filing source integrity failure')
                row['evidence_id']='filing:'+row['id']
                row['synthetic']=False
                for key in ('accepted_at','filed','report_date'):
                    if row[key] is not None:row[key]=row[key].isoformat()
    result=[row for row in result if (not accession or row['accession']==accession)
        and (not section or section in (row['section_heading'],row.get('section_item'),row['section_id']))
        and (not evidence_id or row['evidence_id']==evidence_id)]
    for row in result:
        if sha256(row['original_text'].encode()).hexdigest()!=row['content_hash']:raise ValueError('Filing chunk hash mismatch')
        row.update(corpus_version=snapshot['corpus_version'],model_version=snapshot['model_version'],retrieval_version=snapshot['methodology'])
        from backend.filings.contracts import FilingPassage
        FilingPassage.model_validate(row)
    return result[:limit]


def section_catalog(engine,ticker,cutoff,snapshot,accession):
    if snapshot.get('status')!='ok':return []
    if snapshot.get('adapter')=='synthetic_fixture':
        return list({row['section_id']:{'id':row['section_id'],'heading':row['section_heading'],'item':row.get('section_item')}
                     for row in rows(engine,[ticker],cutoff,snapshot,accession=accession)}.values())
    schema=snapshot['schema'];corpus=snapshot['corpus_schema']
    indexing.infrastructure.schema_name(schema);indexing.infrastructure.schema_name(corpus)
    with engine.begin() as connection:
        connection.execute(text("SET LOCAL statement_timeout='3000ms'"))
        return [dict(row) for row in connection.execute(text(f'''SELECT DISTINCT s.id,s.heading,s.item
            FROM "{corpus}".sec_document_sections s JOIN "{corpus}".sec_documents d ON d.id=s.document_id
            JOIN "{corpus}".sec_document_chunks c ON c.section_id=s.id
            JOIN "{schema}".corpus_members m ON m.chunk_id=c.id AND m.corpus_id=:version
            WHERE d.ticker=:ticker AND d.accession=:accession AND d.accepted_at IS NOT NULL AND d.accepted_at<=:cutoff
            ORDER BY s.id LIMIT 101'''),{'version':snapshot['corpus_version'],'ticker':ticker,'accession':accession,'cutoff':cutoff}).mappings()]


def search(engine,spec,*,authorized_companies,cutoff,snapshot):
    spec=retrieval.SearchSpec.model_validate(spec)
    check_scope(spec.companies,authorized_companies,cutoff)
    if snapshot.get('status')!='ok':return {'status':'unavailable','reason':snapshot.get('reason','Pinned filing snapshot unavailable'),'passages':[]}
    if not _retrieval_slots.acquire(blocking=False):return {'status':'unavailable','reason':'Local filing retrieval capacity reached','passages':[]}
    try:
        if snapshot.get('adapter')=='synthetic_fixture':
            rows(engine,spec.companies,cutoff,snapshot,limit=1) # verify original adapter/version
            result=demo.search(spec,spec.companies,cutoff)
        else:
            model=embedder(os.getenv('FILING_MODEL_DIRECTORY','')) if spec.strategy!='keyword' else None
            result=retrieval.search(engine,spec,authorized_companies=authorized_companies,cutoff=cutoff,
                corpus_version=snapshot['corpus_version'],embedder=model,schema=snapshot['schema'],corpus_schema=snapshot['corpus_schema'])
        verified=[];characters=0
        for hit in result['passages']:
            actual=rows(engine,[hit['ticker']],cutoff,snapshot,evidence_id=hit['evidence_id'],limit=1)
            if not actual:raise ValueError('Evidence no longer eligible in original snapshot')
            row={**hit,**actual[0]}
            if len(row['original_text'])>8000 or characters+len(row['original_text'])>24000:continue
            verified.append(row);characters+=len(row['original_text'])
        return {**result,'passages':verified,'status':'ok' if verified else result['status'] if result['status']!='ok' else 'empty'}
    except Exception:
        return {'status':'unavailable','reason':'Original filing snapshot/model or exact source unavailable; no replacement snapshot used','passages':[]}
    finally:
        _retrieval_slots.release()


def validate_saved(engine,report,collected=None):
    snapshot=report.filing_snapshot
    if snapshot.get('status')!='ok':return True
    try:
        if snapshot.get('adapter')=='synthetic_fixture':
            if snapshot.get('corpus_version')!=demo.VERSION or snapshot.get('model_version')!=demo.MODEL:return False
        else:
            with engine.connect() as connection:
                tables=indexing.tables(connection,snapshot['schema'],snapshot['corpus_schema'])
                version=connection.execute(select(tables['corpus_versions']).where(
                    tables['corpus_versions'].c.id==snapshot['corpus_version'],tables['corpus_versions'].c.complete.is_(True))).mappings().first()
                if not version or version['model_id']!=snapshot['model_version'] or version['retrieval_version']!=snapshot['methodology']:return False
        saved={}
        payloads=[result.model_dump(mode='json') for result in report.results]
        payloads += [value for group in (collected or {}).values() for value in group]
        for result in payloads:
            if result['name'].startswith('filing_'):
                for value in result['data'].values():
                    for passage in value.get('passages',[]):saved[passage['evidence_id']]=passage
        if len(saved)>40:return False
        for identity,old in saved.items():
            if old['ticker'] not in report.plan.companies:return False
            actual=rows(engine,[old['ticker']],report.analysis_cutoff,snapshot,evidence_id=identity,limit=1)
            if not actual or any(actual[0][key]!=old[key] for key in ('content_hash','raw_hash','source_hash','original_text')):return False
        return True
    except Exception:return False


def compare(engine,companies,cutoff,snapshot,accessions,*,section=None):
    if len(accessions)!=2 or len(set(accessions))!=2:raise ValueError('Select two distinct filing accessions')
    groups=[]
    for accession in accessions:
        found=rows(engine,companies,cutoff,snapshot,accession=accession,section=section,limit=201)
        groups.append(found)
    aligned=[]
    headings=sorted({p['section_heading'] for group in groups for p in group},key=lambda value:value or '')
    for heading in headings[:20]:
        spans=[[p for p in group if p['section_heading']==heading] for group in groups]
        state='section_unavailable' if not all(spans) else 'text_identical' if [p['original_text'] for p in spans[0]]==[p['original_text'] for p in spans[1]] else 'text_differs'
        aligned.append({'section':heading,'status':state,'left_evidence_ids':[p['evidence_id'] for p in spans[0]],
            'right_evidence_ids':[p['evidence_id'] for p in spans[1]]})
    excerpts=[];chars=0
    # A long first filing must not consume the entire comparison allowance.
    from itertools import zip_longest
    for pair in zip_longest(*groups):
        for row in pair:
            if row and chars+len(row['original_text'])<=24000:
                excerpts.append(row)
                chars+=len(row['original_text'])
    return {'status':'ok' if all(groups) else 'partial','alignments':aligned,'passages':excerpts,
        'truncated':any(len(group)>=201 for group in groups) or len(excerpts)<sum(map(len,groups)),
        'limitation':'Deterministic comparison of eligible indexed passages in aligned sections. Missing evidence never establishes that a risk disappeared; text differences do not establish materiality.',
        'corpus_version':snapshot.get('corpus_version'),'model_version':snapshot.get('model_version')}
