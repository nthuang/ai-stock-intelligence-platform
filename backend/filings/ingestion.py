"""Explicit bounded SEC primary-document ingestion; no read-path network access."""
import base64
from hashlib import sha256
from datetime import date, datetime, timedelta, timezone
import os
import re
import time
import httpx
from sqlalchemy import select
from backend.financial_data import FORMS, cik_for, digest, filing_time
from backend.financial_ingestion import cached_sec, transport, upsert
from backend.models import FinancialCompany, FinancialFiling, FinancialBudget
from backend.news_cache import exclusive
from backend.filings import storage


def primary_url(cik, accession, filename):
    if (not re.fullmatch(r'\d{10}', cik) or not 0 < int(cik) < 10**10 or
        not re.fullmatch(r'\d{10}-\d{2}-\d{6}', accession) or
        not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,180}\.html?', filename, re.I) or
        '..' in filename):
        raise ValueError('Invalid SEC primary document identity')
    return f'https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace("-", "")}/{filename}'


def sec_transport(url, headers):
    """Only fixed metadata endpoints or strictly constructed SEC HTML paths."""
    if (url == 'https://www.sec.gov/files/company_tickers.json' or
        re.fullmatch(r'https://data\.sec\.gov/submissions/CIK\d{10}\.json', url)):
        return transport(url, headers)
    if not re.fullmatch(r'https://www\.sec\.gov/Archives/edgar/data/\d{1,10}/\d{18}/[A-Za-z0-9][A-Za-z0-9_.-]{0,180}\.html?', url, re.I):
        raise ValueError('Unapproved SEC URL')
    with httpx.stream('GET', url, headers={**headers, 'Accept':'text/html'}, timeout=10, follow_redirects=False) as response:
        response.raise_for_status()
        body = bytearray()
        for block in response.iter_bytes():
            body.extend(block)
            if len(body) > 30_000_000:
                raise ValueError('SEC document exceeds 30 MB')
    return {'raw_base64': base64.b64encode(body).decode('ascii'), 'sha256': sha256(body).hexdigest()}


def candidates(ticker, cik, submissions, forms, limit, now):
    if str(submissions.get('cik', '')).zfill(10) != cik:
        raise ValueError('SEC submission company mismatch')
    recent = submissions.get('filings', {}).get('recent', {})
    count = len(recent.get('accessionNumber', []))
    if count > 10000:
        raise ValueError('SEC recent filings exceed processing bound')
    result = []
    for index in range(count):
        def value(key):
            values = recent.get(key, [])
            return values[index] if index < len(values) else None
        form = value('form')
        if form not in forms:
            continue
        accession = value('accessionNumber')
        source_url = primary_url(cik, accession, value('primaryDocument') or '')
        filed = date.fromisoformat(value('filingDate'))
        accepted = filing_time(filed, value('acceptanceDateTime')) if value('acceptanceDateTime') else None
        if filed > now.date() or accepted and accepted > now:
            continue
        filing = dict(id=digest([ticker, accession]), ticker=ticker, accession=accession,
            form=form, filed=filed, accepted_at=accepted,
            report_date=date.fromisoformat(value('reportDate')) if value('reportDate') else None,
            source_url=f'https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace("-", "")}/{accession}-index.html',
            retrieved_at=now)
        result.append((filing, source_url))
    # Unknown acceptance times sort conservatively by filing date for ingestion only.
    # They remain excluded from strict historical retrieval.
    return sorted(result, key=lambda pair: (pair[0]['filed'], pair[0]['accession']), reverse=True)[:limit]


def refresh_filings(engine, ticker, tokenizer, *, approved=False, forms=('10-K','10-Q','10-K/A','10-Q/A'),
                    limit=4, schema='sec_corpus', now=None, fetch=sec_transport, sleep=time.sleep,
                    approved_documents=None):
    if not approved:
        return {'status':'approval_required','message':'Explicit operator approval required for live SEC requests'}
    if os.getenv('DATA_MODE','live') != 'live' or os.getenv('DEPLOYMENT_MODE') == 'public_demo':
        return {'status':'disabled_offline'}
    from backend import universe
    if ticker not in universe.names(engine):
        return {'status':'unsupported'}
    if not 1 <= limit <= 8 or not forms or not set(forms) <= FORMS:
        raise ValueError('Request 1–8 filings of supported forms')
    identity = os.getenv('SEC_USER_AGENT','')
    if not re.search(r'\S+@\S+\.\S+', identity) or len(identity) < 12:
        return {'status':'configuration_required'}
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError('Aware ingestion timestamp required')
    # Same lock, persistent budgets, request pacing, cache and cooldown as facts.
    with exclusive(engine, 'fundamentals-provider') as connection:
        if connection is None:
            return {'status':'busy'}
        expected = storage.verify(connection, schema)
        jobs, documents = expected['sec_document_ingestion'], expected['sec_documents']
        block = connection.scalar(select(FinancialBudget.last_request).where(FinancialBudget.key == 'sec:blocked'))
        if block and block > time.time():
            return {'status':'rate_limited'}
        company = connection.execute(select(FinancialCompany.__table__).where(FinancialCompany.ticker == ticker)).mappings().first()
        if company and company['synthetic']:
            return {'status':'unsupported'}
        cik = company['cik'] if company else None
        try:
            if not cik:
                mapping = cached_sec(connection, 'https://www.sec.gov/files/company_tickers.json', identity, now, fetch, sleep)
                cik = cik_for(ticker, mapping)
            if not cik:
                return {'status':'unsupported'}
            submissions = cached_sec(connection, f'https://data.sec.gov/submissions/CIK{cik}.json', identity, now, fetch, sleep)
            selected = candidates(ticker, cik, submissions, forms, limit, now)
            if approved_documents is not None:
                actual = {f['accession']:(f['form'],url) for f,url in selected}
                if len(selected) != len(approved_documents) or actual != approved_documents:
                    raise ValueError('Approved filing selection changed')
        except (ValueError, RuntimeError, httpx.HTTPError):
            return {'status':'provider_error','message':'SEC metadata unavailable; previous corpus retained'}
        if not company:
            company = dict(ticker=ticker,cik=cik,name=str(submissions.get('name') or ticker)[:240],sic=None,
                provider='sec',retrieved_at=now,synthetic=False)
            upsert(connection, FinancialCompany.__table__, [company], ['ticker'], update=False)
            connection.commit()
        results = []
        # Oldest first lets amendments link to a base included in the same batch.
        for filing, source_url in reversed(selected):
            if approved_documents is not None and results and results[-1]['status'] not in ('indexed','unchanged'):
                break
            existing = connection.execute(select(FinancialFiling.__table__).where(FinancialFiling.id == filing['id'])).mappings().first()
            if existing and any(existing[key] != filing[key] for key in ('ticker','accession','form','filed','report_date','accepted_at')):
                results.append({'accession':filing['accession'],'status':'metadata_conflict'})
                continue
            upsert(connection, FinancialFiling.__table__, [filing], ['id'], update=False)
            connection.commit()
            job = connection.execute(select(jobs).where(jobs.c.filing_id == filing['id'])).mappings().first()
            if job and job['status'] == 'indexed':
                results.append({'accession':filing['accession'],'status':'unchanged'})
                continue
            if job and job['next_attempt'] > now:
                results.append({'accession':filing['accession'],'status':'cooldown'})
                continue
            attempts = (job['attempts'] if job else 0) + 1
            if attempts > 3:
                results.append({'accession':filing['accession'],'status':'retry_exhausted'})
                continue
            state = dict(filing_id=filing['id'],status='processing',attempts=attempts,updated_at=now,
                next_attempt=now+timedelta(minutes=15),document_id=None,error=None)
            upsert(connection, jobs, [state], ['filing_id'])
            connection.commit()  # a process crash leaves an observable recoverable job
            try:
                payload = cached_sec(connection, source_url, identity, now, fetch, sleep)
                if not isinstance(payload.get('raw_base64'), str) or len(payload['raw_base64']) > 40_000_000:
                    raise ValueError('Cached source exceeds size bound')
                raw = base64.b64decode(payload['raw_base64'], validate=True)
                if len(raw) > 30_000_000 or sha256(raw).hexdigest() != payload['sha256']:
                    raise ValueError('Cached source hash mismatch')
                amends = None
                if filing['form'].endswith('/A') and filing['accepted_at'] and filing['report_date']:
                    base = FinancialFiling.__table__
                    amends = connection.scalar(select(base.c.id).where(base.c.ticker == ticker,
                        base.c.form == filing['form'].removesuffix('/A'), base.c.report_date == filing['report_date'],
                        base.c.accepted_at <= filing['accepted_at']).order_by(base.c.accepted_at.desc(),base.c.id).limit(1))
                identifier, count = storage.store_document(connection, filing, company, raw, tokenizer,
                    retrieved_at=now,source_url=source_url,schema=schema,amends_filing_id=amends)
                state.update(status='indexed',document_id=identifier)
                upsert(connection,jobs,[state],['filing_id'])
                connection.commit()
                results.append({'accession':filing['accession'],'status':'indexed','chunks':count})
            except (ValueError, RuntimeError, httpx.HTTPError, KeyError):
                connection.rollback()
                state.update(status='failed',error='Document processing failed; immutable corpus retained')
                upsert(connection,jobs,[state],['filing_id'])
                connection.commit()
                results.append({'accession':filing['accession'],'status':'failed'})
                # A 403/429 must stop this entire batch, not just this document.
                block = connection.scalar(select(FinancialBudget.last_request).where(FinancialBudget.key == 'sec:blocked'))
                if block and block > time.time():
                    break
        return {'status':'partial' if any(row['status'] in ('failed','metadata_conflict','retry_exhausted') for row in results) else 'ok',
                'ticker':ticker,'filings':results,'scope':'bounded recent submissions; older submissions archives not fetched'}
