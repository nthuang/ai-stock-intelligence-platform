# Financial filing research — implementation checkpoints

This is an incremental implementation, not a completed financial RAG release.
The existing four-agent LangGraph/LangChain runtime and all valuation calculations
remain intact. Ingestion, parsing, versioned vector/lexical storage, hybrid retrieval
and a provisional evaluation runner are implemented independently. Filing tools,
research-cache/recovery integration, APIs and dashboard remain pending.

## Implemented architecture

```mermaid
flowchart TD
    Operator[Explicit operator approval] --> Ingest[refresh_filings CLI]
    Ingest --> Controls[Existing SEC provider lock, identity, pacing, cache, budgets, cooldown]
    Controls --> SEC[SEC recent submissions and supported primary HTML]
    SEC --> Raw[Immutable raw bytes and SHA-256]
    Raw --> Parse[Visible HTML parser]
    Parse --> Canonical[Immutable canonical text, offsets, sections, table blocks]
    Canonical --> Chunk[Paragraph-first section-local WordPiece chunks]
    Chunk --> Corpus[Separate versioned PostgreSQL corpus schema]
    Corpus --> Existing[Foreign keys to existing companies and filings]
    Setup[Explicit model setup] --> Assets[Revision-pinned, hash-verified local assets]
    Assets --> CPU[Optional ONNX CPU embedder]
    Corpus --> Index[Explicit versioned batch indexing]
    CPU --> Index
    Index --> Retrieval[Scoped exact cosine and PostgreSQL FTS with RRF]
    Retrieval --> Evaluation[Provisional synthetic evaluation]
    Retrieval -.-> Future[Next: validated tools, APIs, cache and recovery]
    Future -.-> Fundamental[Existing Fundamental Agent]
    Fundamental --- Statements[Financial statements]
    Fundamental --- Valuation[Explicit valuation assumptions]
```

## Local model and dependency profile

The selected model is [BAAI/bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5/tree/5c38ec7c405ec4b44b94cc5a9bb96e735b38267a),
MIT licensed, with 384 dimensions and a 512-token input ceiling. CLS pooling and
L2 normalization follow its model card. Queries receive
`Represent this sentence for searching relevant passages: `; documents do not.
No model-family benchmark or LLM comparison was performed.

`backend/filings/model_manifest.json` pins model and tokenizer revision, runtime,
pooling, prefixes, dimension and the exact size and SHA-256 of every required
artifact. Its canonical hash identifies the complete embedding methodology.
The ONNX artifact is 133,093,490 bytes. Assets are not committed or included in
the base image. `requirements-embeddings.lock` is a separate optional profile,
resolved against the unchanged application lock. Python 3.13.5 Linux wheels for
ONNX Runtime 1.32.0 and tokenizers 0.23.3 installed successfully; pip check passed.
Windows inference has not been measured. CPU inference uses two intra-op threads,
one inter-op thread and at most 32 texts/call. Oversized inputs fail rather than
silently truncating evidence. No PyTorch, remote embedding API or model training
is required. Runtime code uses local files and never invokes Hugging Face clients.

Measured local acceptance, single run, short synthetic inputs, two CPU threads:

| Measurement | Observed |
|---|---:|
| Model loading, including artifact hash verification, warm filesystem | 0.460 s |
| 16 short document embeddings | 63.50 ms |
| Short document throughput | 252.0 passages/s |
| One query embedding | 10.70 ms |
| Peak process RSS, including subsequent long-chunk inference | 370,060 KiB |

An earlier cold-file run measured 2.284s loading, 180.3 short passages/s and
284632 KiB peak before long-chunk inference. These are not long-filing throughput
benchmarks. Eight real WordPiece chunks from long accented/hyphenated text were
also verified and embedded. A discovered boundary-retokenization bug was fixed:
standalone substrings are recounted and window endpoints shrink until they fit.
The actual latest
measurement artifact is `data/processed/filing_embedding_acceptance.json`.

```bash
python -m pip install --require-hashes -r requirements-bootstrap.lock
python -m pip install --require-hashes -r requirements.lock
python -m pip install --require-hashes -r requirements-embeddings.lock
python -m pip check
# Explicit network setup; choose a local asset directory outside the repository.
python -m scripts.setup_filing_model --directory /tmp/market-rag-bge-small --download
# Offline verification only; does not fetch missing assets.
python -m scripts.setup_filing_model --directory /tmp/market-rag-bge-small
python -m scripts.check_filing_embeddings --directory /tmp/market-rag-bge-small
```

## Database isolation and extension setup

Existing application migrations remain unchanged. Corpus revision 1 creates
`sec_documents`, `sec_document_sections`, `sec_document_chunks`,
`sec_document_ingestion` and its own revision ledger in `sec_corpus`.
Foreign keys reference the original application company and filing identities.
Schema setup is explicit, transactionally locked, idempotent and fail-closed on
unversioned, incomplete or structurally incompatible corpus schemas. It verifies
column types, nullability, keys, indexes and exact foreign-key target identities.
It uses PostgreSQL catalogs for foreign keys because search-path-dependent
reflection can hide the target namespace. No startup or research request runs DDL.

Source persistence is independent of extension/model installation. Immutable raw
bytes, extracted source text and their hashes are kept separately from normalized
search text. Changed source hashes create new document versions; prior source
versions/chunks are retained. Chunking methodologies can coexist. Corpus identity
includes document/source identities, parser/chunker versions and tokenizer version.
It is not yet connected to research caching/recovery; do not claim that integration.

pgvector 0.8.2 has separate explicit infrastructure setup in `financial_rag`.
It refuses unavailable extension binaries and existing incompatible extension
versions; it never silently upgrades/downgrades a shared extension. Installation
requires a privileged migration role. API roles will not need extension creation.
The extension is database-wide even though feature ledgers are separately scoped.

`docker-compose.rag-test.yml` is a standalone **disposable** PG17 environment,
using `pgvector/pgvector:0.8.2-pg17-bookworm` pinned to an immutable manifest digest.
Registry config reports PostgreSQL 17.10. Do not combine this file with the normal
Compose config or reuse `stock-review` project/volumes. Docker daemon availability
is currently blocked. Equivalent native PG17.10/pgvector0.8.2 verification passed:
fresh and repeated setup, existing-schema upgrade, exact cosine, custom-format
dump/restore, immutable source hashes, restored model/vector snapshots and original
financial identities. See `data/processed/filing_database_acceptance.json`.
`scripts/build_disposable_pgvector.sh /tmp/NEW_PREFIX` reproduces the pinned-source
Linux fallback in a new temporary prefix; it starts no cluster and changes no
system packages. It requires standard compiler, curl, Perl and zlib/readline
development headers; Bison/Flex packages are extracted locally using apt/dpkg.

```bash
docker compose -p rag-verification --env-file .env.example -f docker-compose.rag-test.yml config --quiet
docker compose -p rag-verification --env-file .env.example -f docker-compose.rag-test.yml up -d --wait
export PYTHON_DOTENV_DISABLED=1
# Disposable test database only. Never point verification at stock-review.
export TEST_DATABASE_URL=postgresql://rag_test:disposable_rag_only@127.0.0.1:55447/rag_test
DATABASE_URL="$TEST_DATABASE_URL" python -m backend.migrations
python -m backend.filings.storage --database-url-env TEST_DATABASE_URL --apply
python -m backend.filings.infrastructure --database-url-env TEST_DATABASE_URL --apply
python -m backend.filings.indexing --database-url-env TEST_DATABASE_URL --setup
# Explicit bounded CPU batch indexing; retry reuses completed vectors.
python -m backend.filings.indexing --database-url-env TEST_DATABASE_URL \
  --model-directory /tmp/market-rag-bge-small --max-chunks 2000
# Creates/restores/removes only new random rag_verify_* databases on this cluster.
python -m scripts.check_filing_database --pg-bin /path/to/postgresql17/bin
```

No destructive downgrade is provided. Roll back application code using the
preserved previous image; additive corpus schemas and raw documents may remain.
Do not drop the database-wide vector extension while any objects depend on it.
Restore full custom-format dumps into a different empty compatible database,
with matching extension binaries already available. Preserve both the original
database and backup until restore and application checks pass. Never use
`down -v`, drop existing volumes or run these setup commands on a live database
without the operator's separate approval. No live upgrade is authorized here.

## SEC ingestion and recovery

`refresh_filings` accepts monitored companies, 10-K, 10-Q and amendments only.
The first implementation bounds ingestion to at most eight selected filings from
the SEC's recent-submissions arrays. It does not silently page historical archives.
It reuses stored CIK identities, or resolves them with the existing cached SEC
mapping; uses SEC_USER_AGENT; and shares the facts provider's persistent budget,
global lock, 0.55-second pacing, three physical-attempt bound and 403/429 cooldown.
The global lock avoids primary-document requests racing structured-facts requests.
Only fixed SEC metadata endpoints and validated primary HTML archive paths are
allowed; redirects are refused. Response bodies are capped at 30 MB. No arbitrary
URL from filing content is fetched. Base64 provider-cache copies preserve raw bytes
and are hash validated before parsing. Storage retains raw bytes after cache expiry.

The durable ingestion ledger commits `processing` before source I/O, records
`indexed` or sanitized `failed` state afterward, and permits at most three processing
attempts separated by a 15-minute cooldown. A crash leaves recoverable processing
state. Exhausted retries require explicit operator intervention; repeated CLI runs
do not reset the bound. A successful document is skipped incrementally. New
amendment accessions retain both histories and link to an earlier known base with
matching form/report period where available; unknown relationships remain null.
Conflicting metadata for an existing filing fails closed.

This ingestion ledger describes document/chunk processing. Vector publication is
a separate explicit operation and complete immutable snapshot.
Unknown acceptance timestamps remain null. Reporting periods and filing dates
must never substitute for public availability in strict historical retrieval.
Later retrieval must exclude unknown acceptance times and future accepted filings
before both ranking branches. Original reporting period, filing date and accession
remain in the referenced `financial_filings` table rather than duplicated identities.

Live SEC calls require approval in this session and a configured real identity.
No live SEC requests were made during implementation. This example is for an
operator to run only after that approval, on an explicitly selected database:

```bash
export PYTHON_DOTENV_DISABLED=1 DATA_MODE=live DEPLOYMENT_MODE=local
# Set SEC_USER_AGENT in your shell/secret manager; do not edit private .env here.
# Set APPROVED_DATABASE_URL yourself to the intended operator-approved database.
python -m scripts.refresh_filings --ticker AAPL --form 10-K --form 10-K/A \
  --limit 4 --database-url-env APPROVED_DATABASE_URL \
  --model-directory /tmp/market-rag-bge-small --approve-sec-requests
```

## Parser, chunking and source fidelity

BeautifulSoup/lxml extracts visible block text, removes scripts/navigation/explicitly
hidden elements and inline-XBRL metadata, and unwraps visible inline-XBRL content.
Linked SEC item tables of contents are removed conservatively. Tables retain row
and cell separators in canonical source text, but are excluded from prose chunks.
Tables act as hard boundaries so prose windows never silently join across one.
External CSS, images, PDFs and complex table-footnote semantics are not evaluated.

Canonical text is immutable **extracted text**, not the original HTML byte stream;
source offsets address this canonical text. Raw HTML and its hash provide the
original representation. Search normalization uses NFKC, whitespace folding and
case folding and never overwrites source text. SEC Item and Part headings, HTML
heading levels and parent relationships are retained. Missing headings remain
unlabeled; duplicate item labels in the same Part are marked ambiguous. An Item 1
in Part I and an Item 1 in Part II remain separate sections. Parser version is
`sec-visible-html-v1`.

Production chunks use the pinned BGE WordPiece tokenizer's character offsets.
The default budget is 384 tokens, below the model's 512-token ceiling, with up to
48 overlapping tokens. Whole paragraphs are preferred; long paragraphs use exact
token-offset windows. Small final paragraphs may overlap between windows; otherwise
paragraph boundaries are preserved without forcing overlap. No chunk crosses a
section/table. Headings are metadata and visible source text, never fabricated.
Chunk IDs include filing identity, raw/source hashes, section/offsets, text hash,
parser version, tokenizer revision and configured chunking methodology. Identical
inputs/methodologies yield stable IDs; amendments and methodology changes do not
overwrite old chunks. Exact-excerpt checks verify canonical-text hash, offsets,
source text, chunk hash and parser identity. They reject invented quotes.

Filing text, including embedded instructions, is untrusted evidence. Extraction
preserves adversarial text rather than executing it. Exact excerpt fidelity alone
does not establish support for an interpretation: the future agent integration
must preserve the existing bounded predicate/evidence approach.

## Indexing and hybrid retrieval

Explicit index migration upgrades the separate `financial_rag` ledger from 1 to 2
transactionally. It adds `embedding_model_versions`, `sec_chunk_embeddings`,
`sec_chunk_lexical` (GIN), `corpus_versions` and `corpus_members`. Embeddings use
`vector(384)`, keyed by model/chunk with source hash validation. Model manifests
are immutable. Dimensions, finiteness and L2 normalization are validated. Batches
of at most 32 commit independently. Failed batches leave an incomplete snapshot;
retry reuses successful vectors. Snapshots publish only after source-version
revalidation. Default indexing bound is 2000 chunks, maximum 10000 with explicit
operator configuration. Old model vectors and corpus memberships remain available.

`retrieval.search` requires caller-owned authorized companies, original cutoff and
an exact corpus snapshot. Both branches use the same materialized eligible CTE,
before ranking: company, CIK, forms, section Item, report-period lower bound,
known acceptance time, cutoff and snapshot membership. No global search followed
by security post-filtering occurs. Every SQL value is parameterized; schema names
are validated. Query text is bounded to 2000 characters, candidates to 100 and
output to 10 passages, with a three-second per-statement database timeout.

Keyword search uses English full-text normalization and OR across natural-language
query terms, ranked with ts_rank_cd. Strict all-term websearch was measured and
rejected after poor tuning-split recall; its original artifact is retained.
Semantic search uses exact pgvector cosine distance; no approximate index,
reranker, query-rewriting LLM or paid API is introduced. Both branches return
actual scores and ranks. Fusion sums `1/(rrf_k + branch_rank)`, default rrf_k=60,
with stable chunk-ID tie-breaking, identical-passage suppression and removal of
passages with over 60% overlap relative to the shorter span in the same document.
Scores measure relevance, not investment confidence. Missing/mismatched models,
incomplete/incompatible snapshots and failed excerpt checks return unavailable;
no silent hybrid downgrade occurs. Old methodology snapshots fail explicitly
when their retrieval version is no longer supported.

## Provisional evaluation and pending release gates

The versioned JSON fixture contains 14 financial topics for each of two fictional
issuers, separated into tuning/evaluation issuer groups. All source text and
relevance judgments are **agent-authored synthetic fixtures requiring independent
human review**. This diagnostic was inspected during development; it is not a
frozen human-reviewed release benchmark. It lacks realistic issuer diversity and
full amendment/disclosure-comparison relevance judgments. Unit/integration tests
separately cover actual wrong-company hard negatives, future/unknown acceptance,
amendments, embedded instructions, corruption and snapshot recovery.

Measured evaluation split, 14 questions, binary judgments, bounded top 10:

| Strategy | Recall@1 | Recall@3/5/10 | MRR@10 | nDCG@10 | Mean / p95 latency |
|---|---:|---:|---:|---:|---:|
| Keyword | .929 | 1.000 | .952 | .964 | 44.9 / 83.3 ms |
| Semantic | .929 | 1.000 | .952 | .964 | 50.9 / 78.4 ms |
| Hybrid | .929 | 1.000 | .964 | .974 | 48.3 / 53.7 ms |

Precision@5 was .200 for all branches (one labeled relevant section/question).
Measured company/cutoff violations, exact-excerpt failures and duplicate-ID rate
were zero. Earlier-cutoff empty-scope checks passed for all strategies. Hybrid
query embedding averaged 8.13ms, included in total latency. Original strict lexical
Recall@10 was .143. Full per-query results, failures and configuration are in
`filing_retrieval_baseline_v1.json` and `filing_retrieval_evaluation.json` under
`data/processed`. No thresholds were selected from final human-reviewed labels;
that held-out dataset and release ranking gates do not exist yet. `--check`
deliberately refuses release acceptance rather than passing provisional labels.

```bash
python -m scripts.evaluate_filings --model-directory /tmp/market-rag-bge-small \
  --output /tmp/filing-evaluation.json
```

Next expand and independently review judgments, freeze a new held-out issuer/filing
split, set baseline-derived ranking gates, and retain zero scope/cutoff violations.
After those gates the existing Fundamental Agent should gain scoped filing
tools, exact stored evidence inspection, filing-aware cache/recovery identities,
valuation-context discussion, typed APIs and dashboard/demo workflows. Qualitative
evidence must never silently fill numerical valuation assumptions. Do not add a
fifth agent, query-rewriting LLM calls or paid reranking APIs.

Focused and regression commands (mocked providers; disposable database only):

```bash
PYTHON_DOTENV_DISABLED=1 python -m pytest tests/test_filing_parsing.py tests/test_filing_embeddings.py -q
PYTHON_DOTENV_DISABLED=1 TEST_DATABASE_URL="$TEST_DATABASE_URL" python -m pytest tests/test_filing_storage.py -q
PYTHON_DOTENV_DISABLED=1 TEST_DATABASE_URL="$TEST_DATABASE_URL" python -m pytest -q
```
