"""Create a frozen fictional corpus and independent human judgment worksheet."""
from hashlib import sha256
import json
from pathlib import Path
from backend.filings.demo import SECTIONS


def build():
    docs=[]
    def add(id,ticker,accepted,period,sections,form='10-K',split='development'):
        docs.append(dict(id=id,ticker=ticker,accepted_at=accepted,report_date=period,form=form,
            split=split,synthetic=True,sections=sections))
    base={**SECTIONS,'Operating Segments':'Our Instruments segment sells sensor hardware. Our Services segment sells calibration and maintenance contracts. Segment margins are affected by product mix.',
        'Intellectual Property':'We license selected sensor designs and protect calibration software through copyright. Intellectual property disputes could increase costs.'}
    add('demo24','DEMO','2025-03-01T15:00:00Z','2024-12-31',base)
    updated={**base,'Risk Factors':base['Risk Factors']+' Third-party cloud outages now present an additional operational risk.'}
    add('demo25','DEMO','2026-03-01T15:00:00Z','2025-12-31',updated)
    amended={**updated,'Risk Factors':updated['Risk Factors']+' This amendment clarifies that alternate component supplier qualification is incomplete.'}
    add('demo25a','DEMO','2026-04-01T15:00:00Z','2025-12-31',amended,'10-K/A')
    add('demo_future','DEMO','2027-03-01T15:00:00Z','2026-12-31',{'Risk Factors':'Supplier qualification is complete and all deliveries use a new supplier. FUTURE SYNTHETIC HARD NEGATIVE.'})
    add('similar','DEMOL','2026-02-01T15:00:00Z','2025-12-31',{'Business':'DEMOL Demonstration Logistics is fictional and unrelated to DEMO. It transports sensor equipment rather than manufacturing sensors.','Liquidity':'DEMO-like branding does not establish corporate identity. Logistics revenue is freight-based.'})
    add('edu25','EDUCO','2026-02-15T15:00:00Z','2025-12-31',{
        'Business':'EDUCO is fictional. District licenses for language-learning software and teacher training services generate revenue. Its Classroom and Training segments serve public schools in Latin America and Europe.',
        'Risk Factors':'Student privacy rules may restrict data processing. School budget cuts can delay renewals. One national distributor serves a large share of customers; cloud hosting concentration creates supplier risk.',
        'Management Discussion':'Management expects to expand teacher training partnerships and localize curricula. Expectations depend on educational approvals and renewal demand, not assured competitive advantage.',
        'Capital Allocation':'Capital allocation prioritizes content development and hosting resilience. Management plans capital expenditures on secure computing equipment. No repurchases are planned.',
        'Liquidity':'Annual prepaid subscriptions fund working capital. A credit facility requires minimum liquidity; breach could accelerate repayment. Deferred receipts are not profit.',
        'Intellectual Property':'Curriculum copyrights and software licenses can be challenged. Competitors bundle language lessons into larger school platforms, pressuring prices.'},split='held_out')
    queries=[]
    def query(id,ticker,text,relevant,cutoff='2026-06-01T00:00:00Z',section=None):
        queries.append(dict(id=id,ticker=ticker,query=text,cutoff=cutoff,section=section,relevance=relevant,
            split='held_out' if ticker=='EDUCO' else 'development'))
    for id,text,section in [('model','What products and services generate revenue?','Business'),('segments','How do operating segments earn money?','Operating Segments'),
        ('supply','What supply-chain and supplier concentration risks are reported?','Risk Factors'),('competition','What competitive and regulatory pressures are disclosed?','Risk Factors'),
        ('strategy','What business expansion and management strategy are stated?','Management Discussion'),('investment','What capital allocation, capital expenditure and liquidity plans affect cash flow?','Liquidity and Capital Resources'),
        ('ip','What intellectual property risks are disclosed?','Intellectual Property')]:
        query('demo-'+id,'DEMO',text,{f'{doc}/{section}':2 for doc in ('demo24','demo25','demo25a')})
    query('historical','DEMO','Which supplier risks were disclosed in the older annual filing?',{'demo24/Risk Factors':2},cutoff='2025-06-01T00:00:00Z')
    query('longitudinal','DEMO','Compare risk disclosures before and after the amendment.',{'demo25/Risk Factors':2,'demo25a/Risk Factors':2})
    query('missing','DEMO','Show an unavailable section about mining reserves.',{},section='99')
    query('ambiguous','DEMO','What changed?',{'demo25/Risk Factors':1,'demo25a/Risk Factors':1})
    for id,text,section in [('model','How does this business make money and where does it operate?','Business'),
        ('concentration','What customer and supplier concentration may disrupt operations?','Risk Factors'),
        ('regulation','How do privacy rules and public budgets affect reported risks?','Risk Factors'),
        ('strategy','What expansion does management expect and what is uncertain?','Management Discussion'),
        ('allocation','What are capital allocation and capital expenditure priorities?','Capital Allocation'),
        ('liquidity','What provides liquidity and what could trigger credit repayment?','Liquidity'),
        ('competition','How do competition and intellectual property affect this business?','Intellectual Property')]:
        query('edu-'+id,'EDUCO',text,{'edu25/'+section:2})
    return dict(version='financial-retrieval-v2-frozen',provenance='All issuers, filings and disclosures are fictional. No real-issuer claims.',
        judgment_status='pending_independent_human_review',documents=docs,queries=queries,
        gates={'recall@5':.8,'mrr':.75,'company_violations':0,'cutoff_violations':0,'excerpt_failures':0},
        freeze_rule='Development issuers DEMO/DEMOL; held-out issuer EDUCO. Corpus, split and gates frozen before v2 measurement. Do not tune on held-out results.')


def main():
    root=Path('data/evaluation');root.mkdir(exist_ok=True)
    dataset=build();encoded=(json.dumps(dataset,indent=2,ensure_ascii=False)+'\n').encode()
    target=root/'filings-v2.json'
    if target.exists():raise SystemExit('Refusing to overwrite frozen dataset; create a new version instead')
    target.write_bytes(encoded)
    identity=sha256(encoded).hexdigest();(root/'filings-v2.sha256').write_text(identity+'\n')
    review=[]
    for query in dataset['queries']:
        for document in dataset['documents']:
            if document['ticker'] not in (query['ticker'],'DEMOL'):continue
            for section,excerpt in document['sections'].items():
                key=document['id']+'/'+section
                review.append(dict(id=query['id']+'|'+key,query=query['query'],target_company=query['ticker'],cutoff=query['cutoff'],
                    filing_identity=document['id'],filing_company=document['ticker'],form=document['form'],acceptance=document['accepted_at'],
                    reporting_period=document['report_date'],section=section,candidate_excerpt=excerpt,
                    proposed_relevance_grade=query['relevance'].get(key,0),human_approved_relevance_grade=None,
                    human_review_status='pending',reviewer='',reviewer_notes=''))
    (root/'filings-v2-review.json').write_text(json.dumps({'dataset_sha256':identity,'scale':{'0':'irrelevant or ineligible','1':'contextual/partial','2':'directly relevant'},'judgments':review},indent=2)+'\n')
    print(f'Frozen {len(dataset["documents"])} synthetic filings, {len(dataset["queries"])} queries and {len(review)} review judgments; no human approvals supplied')


if __name__=='__main__':main()
