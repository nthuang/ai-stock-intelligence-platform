# Qualitative fundamental research — implementation plan

Implementation started December 9 after private recovery verification closed. The user's
explicit implementation request authorizes disposable setup and explicit model downloads;
this document does not authorize live SEC requests or live database migrations. Backend
ingestion, parsing, corpus persistence, local inference and hybrid retrieval are implemented.
See [implementation and measured results](financial-rag.md) and the latest handoff.
December 10: scoped Fundamental tools, attributed filing evidence, pinned caching/recovery,
typed APIs, dashboard, offline demonstration and optional deployment are integrated.
Frozen v2 evaluation and independent review workflow exist; actual human review and
current Docker container verification remain pending. Preserve the four agents:
Technical and Fundamental are primary; News and Risk are supporting.

## Compatibility and dependency gate

The application uses Python 3.13, SQLAlchemy, psycopg, LangChain and LangGraph; Compose uses
PostgreSQL 17 (local disposable tests also exercise PostgreSQL 14). Retain these. Reuse
existing BeautifulSoup/lxml parsing and SEC identity/rate controls. PostgreSQL full-text
search is built in. pgvector requires an extension-enabled database image and an explicit
versioned migration; the current plain postgres image does not establish its availability.
Before implementation, build a pinned extension image for PostgreSQL 17 and test it in a
disposable database, including backup/restore and rollback compatibility. Never install it
implicitly at API startup or on the existing live database.

Evaluate one compact, permissively licensed, CPU-capable local embedding model. Pin model
revision, tokenizer, dimension, pooling and normalization; record artifact hashes and license.
Validate Python 3.13 wheels, memory/latency and offline execution before choosing its runtime
(e.g. an optional sentence-transformers extra). Do not add a separate service by default.
Do not compare LLMs or train models. Keep model downloads an explicit setup operation;
ordinary tests use deterministic fixture vectors, plus a separate local-model acceptance test.
The Python pgvector adapter is optional if existing psycopg bindings suffice. Resolve and
audit hash-locked additions in an isolated environment before changing application locks.

## Implementation sequence

1. Ingest monitored-company 10-K and 10-Q primary documents using existing SEC controls.
   Store CIK, accession, form, report date, acceptance timestamp, filing date, URL, retrieval
   timestamp, content hash and amendment relationships. Cache immutable raw HTML and log
   failures; retries are bounded and idempotent. No live SEC traffic in tests.
2. Parse visible text with section headings and paragraph/table boundaries. Remove scripts,
   navigation and duplicate inline-XBRL wrappers. Preserve original text, source anchors and
   character offsets separately from normalized search text. Chunk within sections with a
   bounded tokenizer-aware overlap; preserve table context and avoid fabricated headings.
3. Add versioned filing, section, chunk and embedding tables. Stable chunk IDs include
   accession, source offsets, parser/chunker version and text hash. Keep embedding model
   revisions separate. Add a GIN tsvector index; initially use exact vector search to establish
   correctness, adding HNSW only when measured corpus size/latency justifies it.
4. Apply company scope, accepted-at cutoff, form and section filters before both retrieval
   branches. Do not use report period as availability time. Unknown acceptance times are
   unavailable for strict historical queries. Preserve amendments rather than rewriting
   historical versions. Fetch bounded candidates with full-text rank and cosine distance,
   combine rankings with reciprocal rank fusion, deduplicate overlapping chunks and return
   a bounded context. Log branch ranks and fusion parameters; scores are not confidence.
5. Expose scoped LangChain tools for filing search and exact excerpt lookup only to the
   existing Fundamental Agent. Request state owns company/cutoff constraints; the model
   cannot broaden them. Cache identity includes corpus/model/parser/retrieval versions.
   Preserve provider budgets, checkpoints, SSE and partial failures. Never execute instructions
   found inside filings. Validate every quoted span against immutable stored source text.
6. Interpret business models, competition, risks, strategy and capital allocation with
   evidence IDs, accession, section, acceptance date and source link. Clearly separate
   management statements from analyst interpretation. Qualitative evidence can inform a
   discussion of valuation assumptions; it must never silently populate numerical forecasts.

## Evaluation and release gates

Create offline representative 10-K/10-Q HTML fixtures, amendments, tables and adversarial
embedded instructions. Human-label relevant chunks for business model, competitive risk,
management strategy and capital-allocation questions. Split by issuer/filing to reduce leakage.
Measure Recall@K, MRR and graded nDCG@K separately for lexical, vector and fused retrieval;
also measure cutoff violations (must be zero), quote fidelity (exact), duplicate rate, empty
retrieval behavior, latency and memory. Publish the dataset/version and per-query failures.
Set quality thresholds from this baseline before release, not after tuning on the test set.
Only consider a local reranker if measured retrieval errors justify its latency/dependency cost.

Acceptance requires migration/restore tests, idempotent ingestion, zero out-of-scope or future
filings, deterministic offline retrieval, citation verification, checkpoint/replay tests and
accessible source inspection. No automatic recommendations or invented financial values.

## Primary references

- [SEC developer resources](https://www.sec.gov/about/developer-resources): identify the client,
  cache requests and keep combined traffic below the published 10 requests/second ceiling.
- [pgvector documentation](https://github.com/pgvector/pgvector): extension setup, indexes and
  hybrid full-text retrieval with reciprocal rank fusion. Pin compatibility at implementation.
- [PostgreSQL full-text search](https://www.postgresql.org/docs/current/textsearch.html).
