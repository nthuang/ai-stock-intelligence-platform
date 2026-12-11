# Offline performance observations — December 10, 2026

## December 11 PostgreSQL and Docker measurements

Prior artifacts below are preserved. New `fictional_postgres_benchmarks.json`
uses 3,125 independently generated market rows on disposable PostgreSQL 17.10,
Python 3.13.5, WSL2, 12 logical CPUs on the same i5-1245U host. Each workload has
one first call plus **30 warm sequential samples**, measured via TestClient with
actual PostgreSQL queries, not TCP. Docker builds/regression ran concurrently;
these are not controlled idle-machine or production-capacity results.

| Workload | Median ms | p95 ms | Errors |
| --- | ---: | ---: | ---: |
| Technical API | 662.31 | 869.54 | 0/30 |
| Fundamental API | 151.66 | 301.92 | 0/30 |
| Mixed-domain screen, 1 company | 839.99 | 1090.40 | 0/30 |
| Mixed-domain screen, 3 companies | 2328.73 | 5825.91 | 0/30 |
| Hypothetical DCF API | 2.95 | 3.58 | 0/30 |
| Offline research, uncached | 199.00 | 375.16 | 0/30 |
| Research cache SQL storage hit | 2.12 | 5.60 | 0/30 |
| Research cache SQL storage miss | 5.49 | 7.48 | 0/30 |
| Local sentiment, one input | 3.78 | 4.25 | 0/30 |

Peak benchmark-process RSS 408904 KiB. Cache hit/miss checks assert the actual SQL
result; they measure the storage boundary, not full successful model-backed report
cache latency. Full report caching is intentionally disabled in offline product
mode; no provider was mocked/enabled to manufacture a full cache hit. That live
workload remains approval-pending. The first run's public portfolio API measured
its deliberately separate SQLite fixture (67.33/105.06ms); the supplemental
`fictional_postgres_benchmarks_v2.json` adds actual PostgreSQL portfolio-service
replay/performance rather than describing SQLite as PostgreSQL.
The supplemental actual PostgreSQL portfolio service measured median **34.29ms**,
p95 **53.00ms**, zero errors in 30 warm samples. The separate SQLite public
portfolio endpoint remains explicitly identified as such in that artifact.

`fictional_retrieval_benchmarks.json`: six-document frozen fictional corpus, real
BGE/pgvector, one fixed business question, 30 warm queries per strategy:
keyword median/p95 **38.35/66.62ms**, semantic **43.93/56.69ms**, hybrid
**46.75/115.41ms**; zero errors. Corpus preparation/evaluation runs before timing,
so the first measured query is not cold. Human review remains pending; timing
repetition does not alter the split, labels, ranking or quality acceptance.

Reproduce with a disposable TEST_DATABASE_URL and pre-provisioned local assets:

```bash
python -m scripts.benchmark_postgres --samples 30 --sentiment-directory /tmp/market-sentiment-model --output /tmp/pg-benchmark-new.json
python -m scripts.benchmark_retrieval --model-directory /tmp/market-sentiment-bge --output /tmp/retrieval-benchmark-new.json
```

Docker loopback HTTP health (30 samples): median **10.71ms**, nearest-rank p95
**25.21ms**, zero errors. API lifespan/fixture stale-data checks and host resources
are separate from cold process/image startup. Image sizes, startup and idle
memory/CPU snapshots are in [public demo acceptance](fictional-public-demo.md).
No scalability, throughput or maximum-memory claim is supported. Maximum-universe
and concurrent profiling remain future operational work; no infrastructure was added.

Reproducible artifact: `data/processed/release_offline_benchmarks.json`.
Command: `python -m scripts.benchmark_offline --output /tmp/market-benchmarks.json`.
The script forces demo mode and uses only a new in-memory SQLite database; no
personal DB, providers or private .env are used. Python 3.13.5, WSL2/Linux x86_64,
Intel i5-1245U, 12 logical CPUs, 868 stored fixture market rows. Measurements ran
alongside regression activity, not on an idle dedicated benchmark host.

Each workload has one first call and five subsequent warm calls in the same
process. First call is not OS cold boot. API measurements use in-process
TestClient, exclude network/browser paint, and are not Docker/PostgreSQL/live
provider timings. Startup measures lifespan entry only, excluding module imports:
28.17 ms. Whole-process peak RSS: 223936 KiB (includes setup and all workloads).

| Workload | First ms | Warm median ms (n=5) | Warm max ms |
| --- | ---: | ---: | ---: |
| Dashboard HTML response | 33.24 | 14.60 | 15.03 |
| AAPL technical fixture | 551.68 | 264.65 | 291.92 |
| DEMO annual fundamentals | 134.49 | 113.44 | 177.36 |
| Fictional portfolio reconstruction | 261.23 | 49.80 | 51.23 |
| Explicit hypothetical DCF | 16.12 | 2.56 | 3.39 |
| Technical screening, 1 symbol | 230.67 | 228.43 | 256.57 |
| Technical screening, 3 symbols | 660.60 | 697.63 | 717.02 |
| Technical screening, 5 symbols | 1089.17 | 1114.07 | 1151.44 |
| Deterministic Risk Agent request | 1127.86 | 71.91 | 88.63 |

All six research response `cache_hit` flags were false. Warm execution speed is
therefore **not a measured report-cache hit speedup**. Explicit true cache-hit/miss
benchmarking remains pending; ordinary cache correctness has separate tests.
The defined screening workload requests RSI only; maximum 20-symbol mixed-domain
screening, query-count profiling, concurrent throughput and an optimization pass
remain pending. No new infrastructure is justified by this small fixture run.

Real local model acceptance this cycle (single run, not production benchmarks):
BGE load .946s, 16 short passages .09365s, one query .01582s, peak process RSS
411216 KiB. Sentiment load .881s, batch of three .01631s, peak 206516 KiB.
Model artifacts/hashes and actual inference integrity passed. Existing 17-case
sentiment quality figures remain unchanged and independently unreviewed.

Keyword/semantic/hybrid retrieval methodology and prior measured results remain
in financial-rag.md. This cycle reruns frozen retrieval integrity separately; do
not relabel historical timings as newly measured. Real-provider, image-size,
container startup/resources, browser rendering and hosted performance are pending.
