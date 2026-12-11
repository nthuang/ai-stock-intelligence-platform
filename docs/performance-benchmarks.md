# Offline performance observations — December 10, 2026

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
