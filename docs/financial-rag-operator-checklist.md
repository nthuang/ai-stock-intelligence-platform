# Filing RAG operator checklist and bounded real-company pilot

Implementation is complete; operational/relevance acceptance is not. This checklist
does not authorize live provider requests or live database migrations.

- [ ] Independently review the 287 judgments using `filing-relevance-review.md`.
  Leave uncertain rows pending; never bulk-copy agent grades into approval fields.
- [ ] Verify existing local assets with `python -m scripts.setup_filing_model
  --directory /tmp/market-technical-bge` (no download). Run local inference acceptance.
- [ ] Check Docker once with `timeout 8 docker info`. If unavailable, retain the
  blocker and use the documented native disposable PG17 environment; do not loop.
- [ ] Review `docker-compose.rag.yml` using a new project name. Optional dependencies,
  read-only assets and explicit setup are required. Never reuse stock-review volumes.
- [ ] Create a NEW disposable pilot database. Set PYTHON_DOTENV_DISABLED=1 before
  importing application code. Do not modify the private .env or live DATABASE_URL.
- [ ] Obtain explicit operator approval for SEC requests, then configure a real
  SEC_USER_AGENT application/contact identity. The CLI approval flag is not consent.
- [ ] Ingest at most two supported filings each for AAPL, MSFT and NVDA (six HTML
  documents maximum per initial pass), sharing existing SEC budgets/cache/pacing.
- [ ] Explicitly index with the existing pinned BGE model. No startup indexing.
- [ ] Inspect actual extracted Business, Risk Factors and MD&A text, ambiguous/missing
  headings, table exclusions, raw/canonical/chunk hashes and exact source spans.
- [ ] Compare keyword, semantic and hybrid results for business model, management,
  business risks and capital expenditure questions under the same cutoff/snapshot.
- [ ] Compare two eligible accessions explicitly; include amendments when available.
  Missing retrieval is not a disappeared risk; wording changes are not materiality.
- [ ] Independently judge exact quotations and relatedness to valuation assumptions.
  No numeric growth/discount/cash-flow forecasts may be inferred from prose.
- [ ] Only after SEPARATE approval for Groq (and any existing live market refresh),
  enable model-backed Fundamental research and inspect all citations. Otherwise use
  deterministic evidence-only research and direct retrieval. No live call was run here.
- [ ] When Docker becomes available, run isolated builds/HTTP/browser checks from
  financial-rag.md. Hosted CI must be observed separately, never assumed passing.

## Prepared native pilot commands — do not run live steps without approval

Run in WSL, substituting a real contact only after explicit SEC approval. Defaults
below refer only to the retained disposable PostgreSQL cluster, never production.

```bash
export PATH="/tmp/market-technical-venv/bin:/tmp/market-technical-pg17/bin:$PATH"
export PYTHON_DOTENV_DISABLED=1
createdb -h 127.0.0.1 -p 55447 rag_real_pilot
export PILOT_DATABASE_URL=postgresql://nthuang@127.0.0.1:55447/rag_real_pilot
export DATABASE_URL="$PILOT_DATABASE_URL"
python -m backend.migrations
python -m scripts.setup_filing_schemas --database-url-env PILOT_DATABASE_URL
export DATA_MODE=live DEPLOYMENT_MODE=local
export RESEARCH_LLM_ENABLED=false NEWS_ENABLED=false
# After explicit SEC approval only:
export SEC_USER_AGENT='YOUR_APPLICATION YOUR_REAL_CONTACT_EMAIL'
export SEC_DAILY_REQUEST_LIMIT=30
for ticker in AAPL MSFT NVDA; do
  python -m scripts.refresh_filings --ticker "$ticker" --form 10-K --form 10-Q \
    --limit 2 --database-url-env PILOT_DATABASE_URL \
    --model-directory /tmp/market-technical-bge --approve-sec-requests
done
python -m backend.filings.indexing --database-url-env PILOT_DATABASE_URL \
  --model-directory /tmp/market-technical-bge --max-chunks 2000
```

Use the restored Linux Python `/tmp/market-technical-venv/bin/python` or an
equivalent hash-locked environment for every `python` above. The latest two filings
may both be quarterly; inspect the returned accession list rather than assuming
annual coverage. For historical comparison select two eligible reporting periods
in an explicitly bounded second approved pass; include 10-K/A or 10-Q/A as needed.
If the corpus exceeds the explicit chunk limit, review its size before increasing
the bound (maximum 10000); do not truncate a corpus silently.

The direct retrieval API supports keyword/semantic/hybrid, exact evidence lookup
and comparison. Use X-Research-Key and the returned corpus version. Starting the
existing live API also enables its market refresh: do not start it for a pilot
without that provider approval. No real-company scores or acceptance claims can
be recorded until the pilot actually runs. Preserve the frozen synthetic datasets,
SHA-256 files and release gates unchanged; store real-pilot judgments separately.
