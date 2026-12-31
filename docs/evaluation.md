# Testing and evaluation

## Reproduce the checks

Use a clean Python 3.13 virtual environment and a **disposable** PostgreSQL 17 instance with pgvector 0.8.2. Use the [CI job](../.github/workflows/ci.yml) as the reference for pinned packages, service setup and browser installation. The standalone [test database](../docker-compose.rag-test.yml) is an alternative. Do not point test URLs at a shared or operational database.

```sh
python -m pip install --require-hashes -r requirements-bootstrap.lock
python -m pip install --require-hashes -r requirements.lock
export PYTHON_DOTENV_DISABLED=1 DATA_MODE=demo
export TEST_DATABASE_URL='postgresql://USER:PASSWORD@localhost:PORT/TEST_DB'
python -m pytest -q -rs
python -m scripts.backtest_signals --output /tmp/backtest.json
cmp /tmp/backtest.json data/processed/backtest_metrics.json
python -m scripts.evaluate_news --check --output /tmp/news-policy.json
```

The uppercase URL components are placeholders. The suite uses isolated schemas, mocked transport, synthetic filings and frozen inputs. Without the appropriate service, integration tests can skip. Additional guarded tests use `BASELINE_TEST_URL` for a six-table legacy fixture, `RECON_FIXTURE_SOCKET` for isolated synthetic source and destination databases and `MARKET_FIXTURE_SOCKET` for a socket-only regression cluster. These are optional specialist checks. Never bypass their identity guards.

With Node and Playwright Chromium installed, run the following from the same shell. The browser runner creates a fresh test schema, seeds fixtures and starts an ephemeral local API.

```sh
python -m scripts.check_application_browsers
python -m scripts.check_application_browsers --public-demo --harness public
python -m scripts.check_research_resume
```

The public test spans multiple rate windows. It checks navigation, evidence expansion, disabled private controls, forbidden requests, mobile width and external requests. To refresh only fictional screenshots set `PUBLIC_SCREENSHOTS=docs/images` for the public harness.

## Interpret results

| Evidence | What it establishes | Where it stops |
| --- | --- | --- |
| [Historical backtest](../data/processed/backtest_metrics.json) | Exact reproduction of 123 sessions and 85 trades using prior-close signals, next-open entry, same-day exit and 5 basis points per side | Five selected stocks and one short period. The strategy returned −0.6962% versus −3.1452% gross buy-and-hold. Costs differ. No inference of future outperformance. |
| [News policy](../data/processed/news_evaluation.json) | 60 synthetic retrieval checks and 16 claim probes exercised filtering and rejection behavior with no external calls | Authored tests do not measure live search quality or factual accuracy. |
| [Filing retrieval](../data/processed/filing_retrieval_v2_evaluation.json) | Compare lexical, vector and fused rankings against a frozen worksheet | Independent relevance review is incomplete. Do not treat proposed judgments as accepted ground truth. |
| [Local sentiment](../data/processed/sentiment_evaluation_v1.json) | Per-class results and confusion matrix on the saved fixture | Proposed labels await independent review. Text tone is not market direction. |

For retrieval experiments, install the optional hash-locked embedding dependencies, prepare the pinned model with [the setup script](../scripts/setup_filing_model.py) and run [the evaluator](../scripts/evaluate_filings_v2.py) with a local model directory and an output path. Model setup requires separate network access. For sentiment use [model setup](../scripts/setup_sentiment_model.py) and [evaluation](../scripts/evaluate_sentiment.py). The key-free dashboard uses fixtures.

Verify financial results separately from generated answers. Inspect the metric inputs, calculation, fiscal period and observation cutoff, then trace the selected evidence IDs. A model choosing a correct citation is not an independent calculation.
