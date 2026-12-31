# Run the fictional application

Use Docker with Compose v2.24.4 or newer for the override tags. Use a clean checkout on a separate machine or VM for public hosting. Run these commands from the repository root. No personal environment file, provider key, model download or brokerage account is needed.

```sh
docker compose -p observatory-fictional --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml config --quiet
docker compose -p observatory-fictional --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml up --build -d --wait api
```

Open [the dashboard](http://127.0.0.1:18002/dashboard) and [API explorer](http://127.0.0.1:18002/docs). The first build downloads base images and pinned dependencies. Subsequent application use is offline.

## Verify the boundary

- Use the [demo override](../docker-compose.demo.yml) on every command. Running the base file alone can select live mode. The override replaces application environment maps, removes the database port, assigns a dedicated volume and publishes the API to loopback. Leave the automation profile off.
- Migrations initialize a new database. The [fixture generator](../backend/public_demo.py) refuses a nonempty unmarked database and verifies fixture identities and generated market history. Never supply an existing database, alternate DSN, host data directory or personal key mount. The startup checks are defense in depth, not a data sanitizer.
- Check `/health` for `fictional-public-v1`. Only DEMO, DEMOL and EDUCO should appear in the company picker. Select DEMO for news and Ask AI. Financial statements and benchmark series are synthetic. Missing valuation inputs stay visibly unavailable.
- With Python installed run `python -m scripts.smoke_test --base-url http://127.0.0.1:18002`. For the browser check, wait for the next minute to avoid the public quota, then run `TEST_BASE_URL=http://127.0.0.1:18002 node scripts/check_public_dashboard.cjs` from a shell with Playwright installed. See [evaluation](evaluation.md).
- Private writes and durable research are unavailable. Example portfolio analysis uses fictional inputs. The demo has no live credentials, paid model, news search, scheduled transport or mail delivery.

To stop the services while preserving the volume, run

```sh
docker compose -p observatory-fictional --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml stop
```

## Hosting choices

**No hosting bill.** Share the repository with screenshots and a local Compose walkthrough. A static site can serve the presentation, but interactive research needs the API and database.

**Small dedicated VM.** Use a clean host with Docker and persistent storage. Build the same isolated project with the automation profile off. Replace the sample database password in both database and application settings with a unique host-managed secret. Keep the database internal. Expose only an HTTPS reverse proxy to the loopback API, disable response buffering for event streams, apply request size and rate limits, and deny outbound provider traffic at runtime. Keep the demo on one API process if relying on its process-local request limiter. Monitor health, disk capacity and memory. Verify all workflows and denied writes before sharing a URL.

Avoid combining the fictional profile with live, sentiment-model or filing-model overrides. A separate optional local research environment can use the pinned model manifests and pgvector. See [architecture](architecture.md).
