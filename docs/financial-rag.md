# Financial filing research — implementation checkpoints

The financial filing application is integrated into the existing Fundamental
Agent, typed APIs and framework-free dashboard. The four-agent LangGraph/LangChain
runtime and valuation calculations remain intact. Independent relevance review is
still pending; implementation completeness is not retrieval-quality acceptance.
Current Docker builds remain externally unverified because the daemon is unavailable.

## Stored SEC pilot verified December 19, 2026

Use the [read-only restart](research-development-handoff.md#completed-sec-filing-pilot)
and [accession and acceptance ledger](live-provider-validation.md#completed-sec-filing-pilot).
The original extraction remains in sec_corpus (1,249 chunks). Keep its
financial_rag schema separate. Only sec_corpus_v3 and financial_rag_v3
(schema revisions 1 and 2) serve the corrected pilot. Do not republish or
reindex the historical extraction.

| Issuer and form | Accession suffix | Sections | Chunks | Excluded table blocks | Business chunks | Risk chunks | MD&A chunks |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| AAPL 10-K | 26-000026 | 28 | 181 | 59 | 13 | 57 | 15 |
| AAPL 10-Q | 26-000020 | 14 | 71 | 31 | — | 13 | 16 |
| MSFT 10-Q | 26-436133 | 12 | 151 | 57 | — | 52 | 30 |
| MSFT 10-K | 26-323660 | 28 | 239 | 88 | 22 | 51 | 35 |
| NVDA 10-Q | 26-000101 | 12 | 169 | 51 | — | 58 | 34 |
| NVDA 10-Q | 26-000075 | 12 | 119 | 51 | — | 23 | 28 |
| Total | | 106 | 930 | 337 | 35 | 254 | 158 |

All six unamended filings retained identical raw hashes across versions.
Checked issuer/CIK, form, report end, filed and accepted times, accession,
SEC URL and canonical SHA-256. All 930 chunk IDs, hashes, exact character
ranges, table exclusions and token lengths verified against local sources
and the pinned tokenizer (maximum 384 tokens). Only the six preambles
were ambiguous. The private sections-v3.json retains the audit details.

The parser skips detached descendants after removing hidden nodes,
handles nested inline XBRL and rejoins adjacent formatting spans in words
such as BUSINESS, RISK FACTORS and CYBERSECURITY. Repeated DFIN Part/Item
page headers had fragmented MSFT into 222 annual and 128 quarterly sections.
The corrected boundaries preserve the Azure growth discussion and separate
the annual business and risk disclosures. Some page labels and bullets
remain. Liquidity can be inside MD&A. Excluded tables cannot support claims
about complete rendered statements.

### Index and measurements

- BAAI/bge-small-en-v1.5 revision `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a`,
  verified local hashes, ONNX Runtime 1.32.0 and tokenizers 0.23.3.
  Model identity `98db3e4872536ae8be01232a588cfa6ecb8f8b17b4cc332a318b0565034c75e8`.
- Active corpus `a78184f610a9659fb370805a3590089e5e494ef41170009f0e107341a18aaed9`.
  All 930 members link to corrected chunks, with 930 matching English
  full-text entries (GIN) and 930 finite 384-dimensional vectors. Maximum
  unit-norm deviation 1.08e-7. pgvector 0.8.2 uses exact cosine search.
  The 874 distinct normalized texts retain separate source occurrences.
- index-initial.log recorded 930 embeddings in 313.920 s, 320.066 s total
  wall time and 1,419,200 KiB peak RSS. No separate SQL-only timing.
  index-repeat.log recorded 13.481 s, zero new embeddings and the same
  corpus. Recovery measured 39,401,139 bytes for the database including
  history, 4,915,200 for the corrected corpus and 6,004,736 for its index schema.

### Real-company retrieval and independent review

[Ranked IDs and questions](../data/evaluation/sec-real-v1.json) freeze ten
questions per issuer and the same eligibility rules across English keyword,
semantic and reciprocal rank fusion (40 candidates per branch, RRF k=60,
top five). Each strategy returned 135 passages across 27 questions.
Questions 8, 18 and 28 had no eligible evidence before acceptance.
Independent checks of all 405 ranks found zero issuer, time, form, section
or excerpt-integrity violations. Suppress repeated normalized text within
a query while retaining filing-specific occurrences for comparison Q23.

AAPL supply-chain search surfaced global supply risks with hybrid ranking
and credit risk with keyword ranking. All three strategies surfaced Azure
revenue growth and August NVDA GPU controls on the respective prompts.
MSFT capex hits included indirect introductory or segment material.
An item number can recur across parts. For Q30 the 10-Q Item 2 filter
also admitted Unregistered Sales. Use the specific heading or section ID
for MD&A-only inspection.
Six wrong-company or unanswerable prompts still retrieved topical passages
within scope. Similarity cannot establish answerability or confidence.
Abstain when the requested fact lacks evidence. There is no demonstrated
automatic rejection of every unsupported prompt.

At 2026-12-09 21:41:28 UTC the NVDA risk comparison had only the August
filing (23 passages). At 21:41:29 the second became eligible (58 passages).
The alignment reported differing text. Missing evidence cannot establish
disappearance and textual differences cannot establish materiality.

Open the [offline review packet](review-packets/sec-real-v1.html) in a
browser. Review 50 pooled first-rank question/passage pairs and six separate
controls (three future and three wrong-issuer). Check full context by ID
when a short excerpt is insufficient. Grade independently before expanding
suggestions and export the review JSON privately before closing. Human grades
are blank. This pool cannot support Recall@K, MRR, nDCG or a production
accuracy claim. The fictional benchmark and its 287 judgments remain separate.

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
    Retrieval --> Tools[Scoped LangChain tools and exact evidence contracts]
    Tools --> Fundamental[Existing Fundamental Agent]
    Pin[Request-owned cutoff and corpus snapshot] --> Tools
    Pin --> Cache[Cache identity and durable LangGraph state]
    Retrieval --> API[Authenticated bounded filing APIs]
    API --> Dashboard[Fundamental Business Research workspace]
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
Research caching/recovery now includes the pinned corpus/model/methodology and
parameters; recovery never silently selects a newer snapshot.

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
Implementation proceeded while human review remained pending, as requested. The
following integrated workflow is available; quality acceptance remains separate.

## Expanded frozen evaluation and independent review

`data/evaluation/filings-v2.json` and its SHA-256 freeze six fictional filings and
18 questions before v2 measurements. Development issuers are DEMO/DEMOL; EDUCO is
held out. Cases include operating segments, intellectual property, concentration,
regulatory exposure, geography, capital allocation/liquidity, similar issuer names,
amendments, future filings, ambiguous questions and an unavailable section.
No real-issuer disclosures were fabricated or fetched. A real-issuer release corpus
requires separately authorized sourcing and independent judgments.

`filings-v2-review.json` has 287 query/candidate judgments, proposed grades and
blank human grades, reviewer names and review statuses. Follow
[the independent review instructions](filing-relevance-review.md). The evaluator
checks dataset identity, complete judgment coverage, approved/corrected/rejected
status, integer grades and named reviewers. It never marks proposed labels reviewed.

Actual v2 measurements using proposed labels (not human-reviewed):

| Split / strategy | Recall@1 | Recall@3 | Recall@5 | Recall@10 | MRR@10 | nDCG@10 | Mean / p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Development / keyword | .400 | .567 | .567 | .567 | .900 | .627 | 40.1 / 53.3 |
| Development / semantic | .333 | .583 | .617 | .667 | .900 | .653 | 57.9 / 94.9 |
| Development / hybrid | .383 | .633 | .667 | .667 | .950 | .685 | 56.8 / 79.2 |
| Held-out / keyword | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 36.8 / 43.1 |
| Held-out / semantic | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 96.6 / 105.5 |
| Held-out / hybrid | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 50.5 / 64.1 |

Held-out precision@5=.200 for each strategy (one positive section per question).
Mean held-out embedding time: semantic 15.63ms, hybrid 8.52ms. All measured company,
cutoff and excerpt-integrity violations were zero; duplicate-ID rate zero; missing
section empty checks passed. Development recall exposes a real evaluation caveat:
multiple positive filing-specific labels can be suppressed by ordinary duplicate
removal. Comparison explicitly preserves filing provenance. The seven-query,
one-issuer held-out set is small/easy; its perfect scores are not production quality.
Per-query failures are retained in `filing_retrieval_v2_evaluation.json`; no model,
ranker or retrieval thresholds were tuned after viewing held-out v2 results.

Pre-frozen ranking gates are Recall@5>=.80 and MRR>=.75 on the held-out split,
plus zero company/time/integrity violations. Actual independent review is mandatory
for acceptance. `--check` currently exits unsuccessfully because review is pending.
Hard security/integrity violations fail the runner even without `--check`.

```bash
PYTHON_DOTENV_DISABLED=1 python -m scripts.evaluate_filings_v2 \
  --model-directory /tmp/market-rag-bge-small --output /tmp/filing-v2.json
# Release-quality check: expected to fail until actual independent review and gates pass.
PYTHON_DOTENV_DISABLED=1 python -m scripts.evaluate_filings_v2 \
  --model-directory /tmp/market-rag-bge-small --output /tmp/filing-v2.json --check
```

## Fundamental Agent and evidence boundary

Only Fundamental owns `filing_search`, `filing_list`, `filing_section` and
`filing_compare`. StructuredTool inputs cannot set cutoff, SQL, URL, corpus or model
identity. Companies are subsets of the request-owned plan; sections/accessions can
only narrow eligible evidence. Calls share existing deadlines, tool limits and
duplicate-read caching. Local retrieval has two process-wide slots and a shared
locked, local-only model instance. Simple numerical/educational routes remain
provider-free. Qualitative objectives collect filings alongside statement evidence;
explicit valuation requests still use the original deterministic engine.

FilingPassage records contain company/CIK, accession/form, dates/acceptance/reporting
period, section, exact canonical excerpt/offsets, raw/source/chunk hashes, versions
and corpus/model identities. Source reads check raw bytes and canonical text hashes
in PostgreSQL, exact canonical substring, chunk hash and source identity. Original
HTML bytes are never described as the canonical extracted text. Synthetic demo
sources have no purported SEC link.

Qualitative findings use a bounded evidence-only contract: `filing_quote` or
`valuation_context`, with an exact eligible quotation. Arbitrary prose, conclusions,
wrong-company IDs and invented quotations are rejected. Server-rendered language
attributes the excerpt to the filing/company/management and distinguishes it from
independently established fact. Exact matching does **not** prove semantic
entailment; this release deliberately falls back to attributed evidence rather
than unrestricted model-written business narratives. Embedded source instructions
remain untrusted. No live Groq quality test was authorized or run.

Valuation context may explain what disclosures the user should inspect alongside
explicit growth, margin or investment assumptions. It never derives growth,
discount rates, FCFF/FCFE or price targets. The workspace can prepare a filing
question; the existing valuation transfer button then attaches the user's explicit
assumptions while preserving that context. Numerical controls are unchanged.

## Snapshot caching, comparison and recovery

Qualitative requests pin a complete corpus/model/methodology/parameter identity
before graph execution, including before durable request validation. The snapshot
is serialized as JSON in graph state, included in cache identity and reused by all
tools. New corpus publications affect new requests, not existing executions.
Recovery validates original snapshot availability and stored filing evidence.
Missing original versions or changed source hashes yield a bounded partial result
with a warning; no newer disclosure is substituted. Provider-attempt accounting
remains unchanged. Sanitized SSE filing events report status and passage counts,
never raw provider output or private reasoning.

Ordinary search suppresses duplicate passages. `preserve_filings` retains identical
text across different filing documents. Explicit comparison reads eligible indexed
passages from two accessions without top-k search, aligns section headings and
labels text identical, text different or section unavailable. It retains both sets
of evidence IDs, bounded excerpts and truncation indicators. Different wording is
not a materiality judgment. A missing section or unretrieved passage never means
that a risk disappeared.

## APIs and dashboard

Private filing routes require X-Research-Key using the existing research key
(notification-key fallback). Public-demo routes use only the fictional fixture
adapter regardless of configured private schemas/weights. Existing public rate
limits remain in force. No route ingests, indexes, invokes LLMs or downloads assets.

| Route | Behavior |
|---|---|
| GET /filings/readiness | Snapshot and lexical/model readiness; present assets are verified on first inference |
| GET /filings/{ticker} | Paginated eligible metadata, amendment/index labels |
| GET /filings/{ticker}/{accession} | Bounded source sections/excerpts |
| GET /filings/{ticker}/{accession}/sections | Same section explorer contract |
| POST /filings/search | Typed query, company/forms/sections/period/cutoff/strategy/top-k |
| POST /filings/compare | Two eligible accessions and optional aligned section |
| GET /filings/evidence/{evidence_id} | Exact source verification under company/cutoff/snapshot |

Search returns corpus/model identities and diagnostics; source inspection retains
the original search cutoff/snapshot. Responses cap passages/context, reject unknown
fields and do not expose unlimited raw HTML. Missing data/model/snapshot states are
explicit. Disabled live RAG performs no schema setup or model load.

Open Fundamental Analysis → Business Research / Financial Filings. Explore filings,
open available sections, choose keyword/semantic/hybrid search and filters, inspect
the exact source, or compare periods/amendments. Suggested questions transfer into
the AI Research Terminal with company/cutoff and Fundamental selected. The offline
DEMO uses deterministic topic-bag fixture vectors, clearly labeled as **not**
production semantic retrieval quality. It supports all three modes without model
weights, SEC, Yahoo, Tavily, Groq or external embedding requests. Actual BGE semantic
quality is measured separately by the native model/evaluation acceptance commands.

## Optional deployment and safe commands

Normal images remain free of optional inference dependencies. `INSTALL_EMBEDDINGS=true`
installs the existing hash-locked profile. `docker-compose.rag.yml` opts into the
pinned PG17/pgvector image, optional dependencies and a read-only verified-asset
bind mount. The host directory must already exist; Docker does not create/download
weights. `rag-setup` is an explicit setup-profile job, not API startup DDL.
Keep `FILING_RAG_ENABLED=false` for ordinary private operation until explicitly set up.

Offline UI on a **new disposable** native database:

```bash
export PATH="/tmp/market-rag-pg17/bin:$PATH"
export PYTHON_DOTENV_DISABLED=1 DATA_MODE=demo DEPLOYMENT_MODE=public_demo
createdb -h 127.0.0.1 -p 55447 rag_ui_demo
export DATABASE_URL=postgresql://nthuang@127.0.0.1:55447/rag_ui_demo
/tmp/market-rag-clean-20261209/bin/python -m backend.migrations
/tmp/market-rag-clean-20261209/bin/python -m scripts.ingest --mode demo
/tmp/market-rag-clean-20261209/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 18062
```

Visit http://127.0.0.1:18062/dashboard. This creates no live-provider workload and
needs no model weights. `createdb` safely refuses an already-existing name.
Restart the retained disposable cluster using the exact handoff command if needed.

Optional Docker verification when the daemon is available, always with a new
project and explicit demo override (never stock-review):

```bash
docker compose -p rag-app-check --env-file .env.example -f docker-compose.yml \
  -f docker-compose.rag.yml --profile setup config --quiet
# Prepare model assets explicitly first; set FILING_MODEL_HOST_DIRECTORY to that directory.
docker compose -p rag-app-check --env-file .env.example -f docker-compose.yml \
  -f docker-compose.rag.yml -f docker-compose.demo.yml build api
docker compose -p rag-app-check --env-file .env.example -f docker-compose.yml \
  -f docker-compose.rag.yml -f docker-compose.demo.yml up -d --wait api
docker compose -p rag-app-check --env-file .env.example -f docker-compose.yml \
  -f docker-compose.rag.yml -f docker-compose.demo.yml run --rm rag-setup
docker compose -p rag-app-check --env-file .env.example -f docker-compose.yml \
  -f docker-compose.rag.yml -f docker-compose.demo.yml exec -T api \
  python -m scripts.smoke_test --base-url http://localhost:8000
```

These container commands are manual/unverified in the current environment. Live
private DATA_MODE=live also enables the application's existing market refresh;
do not start it without separate approval for that provider workload. Live filing
ingestion still requires the explicit SEC identity and approval flags above.
No existing database, stock-review service/volume or private .env was changed.

Focused and regression commands (mocked providers; disposable database only):

```bash
PYTHON_DOTENV_DISABLED=1 python -m pytest tests/test_filing_parsing.py tests/test_filing_embeddings.py -q
PYTHON_DOTENV_DISABLED=1 TEST_DATABASE_URL="$TEST_DATABASE_URL" python -m pytest tests/test_filing_storage.py -q
PYTHON_DOTENV_DISABLED=1 TEST_DATABASE_URL="$TEST_DATABASE_URL" python -m pytest -q
```
