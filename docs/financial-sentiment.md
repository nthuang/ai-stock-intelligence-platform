# Financial news and sentiment

News sentiment extends the existing News and Sentiment Agent. It reads stored
observations; it does not predict prices or substitute for financial analysis.

## Sources and observation history

The existing Tavily/Yahoo RSS relevance, source-policy and provider-budget gates
remain authoritative. Newly retrieved accepted articles persist a canonical URL,
publisher, title (300 characters), available excerpt (1,500 characters), associated
companies, source category, publication/retrieval/first-observed times, provenance
and content hash. No arbitrary article scraping or full-article storage was added.
Cache expiry does not remove observations. Cache hits cannot manufacture an older
first-observed date. Changed text creates a new immutable observation.

Application migration 3 adds observations/classifications; migration 4 adds the
separate portfolio journal. Use explicit approved migration procedures, never API
startup, to upgrade an existing database. Storage refuses new observations at
50,000 per company or 200,000 globally rather than deleting historical evidence.

Canonical URLs, exact content and normalized headlines group duplicates, with a
bounded 48-hour near-headline comparison (at least eight words, similarity .92).
This is a conservative coverage heuristic, not independently validated event
resolution. Categories distinguish company reporting, broader market context,
analyst opinion, holdings reports, comparison/opinion and speculative language.
Existing relevance checks reject unrelated coverage before persistence.

## Optional pinned local model

Selected the six-layer financial DistilRoBERTa model
[mrm8488/distilroberta-finetuned-financial-news-sentiment-analysis](https://huggingface.co/mrm8488/distilroberta-finetuned-financial-news-sentiment-analysis),
using the Xenova quantized ONNX export. Its origin card declares Apache 2.0;
the export is derived from that origin. Training-corpus rights should still be
reviewed for the intended deployment; no third-party training dataset is bundled.
The compact CPU export reuses the existing optional BGE inference dependencies;
BGE embeddings and the filing index are unchanged.

Export/tokenizer revision: `e6953e30167c7fc3d1ad62f3df31617dd712fbc1`.
Origin revision: `ae0eab9ad336d7d548e0efe394b07c04bcaf6e91`.
`backend/sentiment/model_manifest.json` pins all artifact SHA-256 hashes, label
mapping, ONNX Runtime 1.32.0 and tokenizer 0.23.3. The 82.8 MB quantized ONNX
artifact runs with two intra-op threads, one inter-op thread, batch limit 16 and
256 tokens. Missing/corrupt assets fail explicitly. No startup download or
automatic background inference occurs. The readiness endpoint reports file
presence only; the explicit acceptance command verifies hashes and inference.

Classification uses only the stored title/excerpt. Results preserve actual
analyzed text (including decoded truncation), input hash, all three normalized
classifier scores, model/methodology IDs, classification time and source ID.
Maximum score below .55 abstains. These scores are uncalibrated. The scope is
general English financial text tone: a multi-company article can have opposite
implications for different companies that this model cannot resolve.

Eleven transparent keyword event categories cover earnings, guidance/revenue,
products, acquisitions, regulation, litigation, management, distributions,
analyst changes, macroeconomics and disruptions. Each retains the exact supporting
text quote. A keyword mention does not establish that an event occurred or resolve
negation, speculation or target-company implications.

## Historical methodology and API

`POST /sentiment/history` accepts one to four companies, aware cutoff/start times,
a maximum 366-day range, rolling window 1–30 and a single model version. Strict
mode requires both first observation and classification at or before cutoff;
publication time alone cannot establish historical availability. Retrospective
mode explicitly discloses later collection/classification. No history is fabricated.

Latest eligible content per URL is clustered before counting. Conflicting
classifications within one coverage cluster produce one mixed/abstained event;
incomplete classification stays unavailable. Raw article labels/counts remain
visible beside unique-event counts. Models are never pooled. The signed daily
index is `(positive - negative) / (positive + neutral + negative)` over classified
unique events. Empty denominator is unavailable, not zero. Rolling values pool
counts across the window. Dispersion is the population standard deviation of
event labels coded -1, 0 and +1. Abstentions/unclassified events are excluded from
that denominator and displayed separately. Daily coverage, mixed events, latest
publication/observation and gap days explain sparse or stale results.

The dashboard shows distributions, count/trend charts, company comparisons,
source cards, exact input, scores, timestamps, event quotes and missing-coverage
warnings. When at least three coverage days match stored closes, a separate-scale
price chart shares the dates; prices are current revised observations, gaps stay
missing, and alignment does not imply causation or prediction. Research transfer
uses existing SSE. Four scoped News Agent tools read
the same deterministic snapshot; validated evidence renders counts and dates from
service output. Cache identities include observation, classification and model
versions. Stored sentiment statistics require no external provider or LLM.

## Measured evaluation and limitations

`data/evaluation/sentiment-v1.json` contains 17 original CC0 fictional challenge
cases with authored proposed labels, **independent human review pending**. Labels
remain separate from predictions in `data/processed/sentiment_evaluation_v1.json`.
Actual CPU inference: accuracy **0.705882**, macro precision **0.750000**, macro
recall **0.768519**, macro F1 **0.710317**. The artifact retains per-class scores,
confusion matrix and individual outputs. Load 1.055 seconds; mean single input
5.58 ms; peak Linux process RSS 202,336 KiB. These single-run small-set numbers
do not establish production accuracy, calibration or trading profitability.

The offline demo uses fictional DEMO news and explicitly separate fixture labels
(`fictional-sentiment-fixture-v1`), not real-model outputs. Real inference has its
own explicit acceptance command and hash validation.

## Explicit setup and verification

Run from the repository with a Python 3.13 virtual environment. Downloads below
are explicit operator actions; all subsequent checks use local assets.

```bash
python -m pip install --require-hashes -r requirements-bootstrap.lock
python -m pip install --require-hashes -r requirements.lock
python -m pip install --require-hashes -r requirements-embeddings.lock
python -m scripts.setup_sentiment_model --directory /tmp/sentiment-model --download
python -m scripts.check_sentiment_model --directory /tmp/sentiment-model --output /tmp/sentiment-acceptance.json
python -m scripts.evaluate_sentiment --directory /tmp/sentiment-model --output /tmp/sentiment-evaluation.json
PYTHON_DOTENV_DISABLED=1 python -m pytest tests/test_sentiment.py -q
```

For an explicitly selected already migrated database, classification is a bounded
operator job (no news retrieval):

```bash
python -m scripts.classify_news_sentiment --directory /tmp/sentiment-model --database-url-env APPROVED_DATABASE_URL --ticker AAPL --limit 100
```

Set `SENTIMENT_MODEL_DIRECTORY` for readiness. Optional Compose overlay
`docker-compose.sentiment.yml` mounts provisioned assets read-only; it neither
downloads nor classifies. See the current handoff for disposable PostgreSQL,
browser verification and outstanding acceptance gates.

## Real news pilot December 19, 2026

The 27 immutable company observations represent 25 distinct URL/content
pairs from ten source hosts. Two stories were stored for two relevant
tickers each. Cross-ticker associations are retained. Within a ticker
there were zero duplicate URL/content insertions and no distinct rows
collapsed into a syndicated cluster. The 27 classifications therefore
count company observations. Six rows mention multiple monitored companies.
No conflicting publication dates occurred for repeated canonical URLs.
The duplicate-date fixture verifies that conflicting metadata on identical
content cannot backdate or replace its original observation. Changed text
is versioned independently. No article page was opened. Publisher denotes
the supplied link host, which can be a syndicator. Neither availability
of the linked page nor original authorship has been independently verified.

Tavily applied the December 18 exchange-session filter. RSS supplied a
separate feed snapshot on December 19. Valid publication times span
2026-12-18 06:05:35 to 2026-12-19 15:52:08 UTC. First observations
span December 19 16:22:17–16:22:36 UTC. Classification time was
16:23:34.859124 UTC. Strict selection immediately before the first
observation returned nothing. One microsecond before classification the
27 observations were visible without labels. No later labels were exposed.

The stopped Docker container market-optional-models-20261211 retained
the exact files at /tmp/models/sentiment. Copied config.json,
tokenizer.json, tokenizer_config.json and onnx/model_quantized.onnx into
the persistent private sentiment directory. Verified all four sizes and
SHA-256 values against [the pinned manifest](../backend/sentiment/model_manifest.json).
Revision `e6953e30167c7fc3d1ad62f3df31617dd712fbc1`, ONNX Runtime 1.32.0,
tokenizers 0.23.3 and CPU inference. Model fingerprint
`a64850112905d926d54c00f3ba653da7ed8f61cf1026ff3e4d4b1285481effd8`.
No download, alternate model or API inference. Acceptance passed all
three label checks and truncation. The explicit job added 27 rows, then
zero on repeat. Read-only replay in the same batch order reproduced the
analyzed text, labels and finite normalized scores within 1e-6. Three
inputs were truncated at 256 tokens. Rechecked on the restored database.

| Company | Positive | Neutral | Negative | Abstained | Total | Seven-day signed index |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| AAPL | 5 | 4 | 0 | 0 | 9 | +0.556 |
| MSFT | 3 | 4 | 4 | 0 | 11 | −0.091 |
| NVDA | 2 | 4 | 1 | 0 | 7 | +0.143 |

Only December 18–19 had publication coverage. The rolling values through
December 19 reflect those sparse inputs. Missing days stay unavailable.
General excerpt tone cannot establish returns or describe the stance
toward every referenced issuer. The financial relevance of a corporate
partnership, product item or opinion may be indirect. Check ambiguous
comparisons, a target reduction paired with upside language and cases
where the headline and excerpt carry different signals.

The private news-real-v1.private.html review covers all 27 rows. Inspect
tone and issuer relevance independently, then expand the predicted label
and exact analyzed input. Export the private JSON before closing. The
packet includes no remote resources. No human decisions, accuracy or
classification-quality scores are claimed. The original 17-case fictional
evaluation remains unchanged.
