"""Immutable fictional filing fixture adapter. No network, model weights or SQL."""
from datetime import datetime,timezone
from hashlib import sha256
import re
from backend.filings.parsing import digest, normalized

VERSION = 'demo-filings-v1'
MODEL = 'deterministic-fixture-v1-NOT-production-semantic-quality'
SECTIONS = {
    'Business': 'DEMO Learning Company is fictional. We design industrial water sensors and sell calibration subscriptions to municipal utilities and factories. Revenue comes from sensor shipments and recurring service renewals. Operations are in North America and Western Europe.',
    'Risk Factors': 'We depend on a single supplier for specialized sensor components. Supplier disruption could delay shipments. Our largest customer represents a significant share of sales. Lower-priced competitors and changing product certification requirements could reduce demand.',
    'Management Discussion': 'Management states that its priorities are improving sensor reliability, expanding calibration subscriptions and opening a European service center. These are management expectations, not assured outcomes.',
    'Liquidity and Capital Resources': 'We plan capital expenditures for testing equipment and an additional calibration facility. Cash reserves and a revolving credit facility support working capital. Investment spending could reduce near-term free cash flow. No numerical forecast is provided.'}


def passages():
    rows=[]
    for number,period,accepted,form in [(1,'2024-12-31','2025-03-01T15:00:00+00:00','10-K'),
        (2,'2025-12-31','2026-03-01T15:00:00+00:00','10-K'),
        (3,'2025-12-31','2026-04-01T15:00:00+00:00','10-K/A')]:
        accession=f'DEMO-ANNUAL-{number}'
        sections=dict(SECTIONS)
        if number>=2:
            sections['Risk Factors']+=' We newly disclose reliance on third-party cloud infrastructure for calibration monitoring.'
        if number==3:
            sections['Risk Factors']+=' This amendment clarifies that an alternate component supplier is being qualified; no completion date is assured.'
        offset=0
        for heading,body in sections.items():
            value=heading+'\n\n'+body
            identifier=digest(VERSION,accession,heading,value)
            rows.append(dict(id=identifier,evidence_id='filing:'+identifier,ticker='DEMO',cik='SYNTHETIC',
                accession=accession,form=form,filed=accepted[:10],accepted_at=accepted,report_date=period,
                document_id=digest(VERSION,accession),section_id=digest(accession,heading),section_heading=heading,
                section_item={'Business':'1','Risk Factors':'1a','Management Discussion':'7','Liquidity and Capital Resources':'7'}[heading],
                original_text=value,normalized_text=normalized(value),start_offset=offset,end_offset=offset+len(value),
                content_hash=sha256(value.encode()).hexdigest(),source_hash=digest(VERSION,accession,sections),raw_hash=digest('synthetic',accession,sections),
                parser_version='synthetic-canonical-v1',chunking_version='synthetic-section-v1',tokenizer_version='fixture-words-v1',
                source_url=None,synthetic=True,source_kind='filing_passage_uninterpreted',amendment=number==3))
            offset+=len(value)+2
    return rows


def eligible(companies,cutoff,forms=None,sections=None):
    return [dict(row) for row in passages() if row['ticker'] in companies and datetime.fromisoformat(row['accepted_at'])<=cutoff
        and (not forms or row['form'] in forms) and (not sections or row['section_item'] in sections)]


def vector(value):
    """Transparent topic-bag adapter, not learned semantic embeddings."""
    groups=[r'business|products?|sensors?|revenue|services?|customers?',r'risks?|suppli|compet|regulat|cloud',
        r'management|strateg|expan|priorit',r'capital|liquid|cash|credit|investment|expenditure']
    return [len(re.findall(pattern,value.lower())) for pattern in groups]


def search(spec,companies,cutoff):
    from backend.filings.retrieval import fuse
    words=set(re.findall(r'[a-z]{3,}',spec.query.lower()))-{'what','does','with','from','the','and','are','how'}
    query=vector(spec.query)
    branches={}
    for branch in (['keyword','semantic'] if spec.strategy=='hybrid' else [spec.strategy]):
        ranked=[]
        for row in eligible(companies,cutoff,spec.forms,spec.sections):
            if spec.cik and spec.cik!=row['cik']:continue
            if spec.report_start and row['report_date']<spec.report_start.isoformat():continue
            lexical=sum(row['normalized_text'].count(word) for word in words)
            score=lexical if branch=='keyword' else sum(a*b for a,b in zip(query,vector(row['original_text'])))
            if score>0:ranked.append({**row,'score':float(score)})
        branches[branch]=sorted(ranked,key=lambda r:(-r['score'],r['id']))[:spec.candidates]
    hits,duplicates=fuse(branches,top_k=spec.top_k,rrf_k=spec.rrf_k,preserve_filings=spec.preserve_filings)
    for row in hits:row.pop('score',None)
    return {'status':'ok' if hits else 'empty','passages':hits,'corpus_version':VERSION,'model_version':MODEL,
        'diagnostics':{'adapter':MODEL,'score_meaning':'Synthetic fixture relevance only; not investment confidence or production semantic quality',
            'suppressed_duplicates':duplicates,'branch_counts':{k:len(v) for k,v in branches.items()}}}
