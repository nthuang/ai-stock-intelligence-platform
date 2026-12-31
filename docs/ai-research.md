# Evidence-grounded research

## From a question to a report

The [LangGraph workflow](../backend/agents/graph.py) validates scope and cutoff before a supervisor routes the request. A simple question may take a direct path or require clarification. For a multi-domain report the graph checks the cache, dispatches applicable evidence and analyst nodes, then synthesizes a report. Each specialist has a bounded tool set.

| Specialist | Evidence |
| --- | --- |
| Technical | Prices, trailing indicators, confirmed structure and events |
| Fundamental | Period-aligned statements, valuations and SEC passages |
| Quantitative | Returns, benchmark comparisons, drawdown and portfolio risk where authorized |
| News and sentiment | Dated excerpts, coverage gaps and local classifications |

[Tool dispatch](../backend/agents/tools.py) limits scope. Python computes the financial values. Evidence records carry identifiers and context. Model-selected findings must pass validation before the server renders them. Inspect the cited value, period and source independently of the prose. Validation can reject an unsupported reference but cannot guarantee that the underlying source or interpretation is correct.

The private on-demand path can use Groq within an independent budget. Missing coverage, exhausted limits or failed validation may produce a partial or deterministic answer. The fictional demo uses the offline path. It demonstrates routing and evidence inspection without live model generation.

## SEC retrieval

1. Preserve filing identity, content hash, timestamps and section boundaries. Split supported documents into traceable passages.
2. Generate 384-dimensional vectors locally using [BGE small English v1.5](../backend/filings/model_manifest.json). Store versioned embeddings with pgvector and maintain a PostgreSQL full-text index.
3. Restrict eligibility by authorized companies, dates, version and corpus membership **before** ranking. Compare full-text search with exact cosine similarity.
4. [Hybrid retrieval](../backend/filings/retrieval.py) adds `1 / (k + rank)` for each list containing the passage, with default `k = 60`. Stable identifiers break ties. The score ranks candidates and has no probabilistic meaning.
5. Inspect the cited accession, section and excerpt in Filing Explorer. Corpus completeness and relevance are separate questions.

## News and local inference

The [observation store](../backend/sentiment/observations.py) retains dated excerpts and content hashes. Repeated coverage can otherwise dominate a timeline. The local [financial DistilRoBERTa classifier](../backend/sentiment/model_manifest.json) uses a pinned artifact and can abstain below its confidence threshold. The label describes the text's tone. It provides no estimate of investment return.

The demo uses fictional titles and deterministic fixture labels. For genuine local model validation see [testing and evaluation](evaluation.md).
