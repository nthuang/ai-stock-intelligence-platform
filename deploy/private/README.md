# Market Observatory on this PC

Open [the dashboard](http://127.0.0.1:18001/dashboard). It uses the reconciled private copy. No key is needed to browse prices and fundamentals.

**After reboot** open Docker Desktop manually. Both private containers use `unless-stopped`. If you deliberately stopped them, use the start command below. Windows login startup is unchanged. The dashboard is loopback-only. Mobile-width testing uses the same URL on this PC.

From the repository in PowerShell, run `Set-Location deploy/private`. Then use one of these commands.

```powershell
docker --context desktop-linux compose ps
docker --context desktop-linux compose up -d --no-build --pull never --wait
docker --context desktop-linux compose stop
```

These operate on **observatory-private**. Never run the root Compose stack to start this dashboard. Its live ingestion, migrations and n8n are separate. Keep the original stock-review containers stopped.

## Using research and filings

Research uses stored evidence with deterministic fallback. A partial report can mean model generation is off. The app will not fetch fresh data. The latest market session is December 18, 2026. Health reports degraded when observations are stale or some companies lack the latest session. The database and API can both be healthy while prices are stale.

For the private key field in Research or Filing Explorer, use this optional local PowerShell command on a trusted PC with clipboard history and cloud sync off. It copies the new local key without printing it. Paste only into this local dashboard, then clear the clipboard with the second command. Do not share the key.

```powershell
docker --context desktop-linux exec observatory-private-api-1 cat /srv/keys/research | Set-Clipboard
```

```powershell
Set-Clipboard -Value ''
```

## What is running

- PostgreSQL 17.12 and pgvector 0.8.2 on the new `observatory-private_data` volume, with TCP disabled. Unix socket access uses peer authentication through `observatory-private_socket`. Only the new API uses the read-only appuser role. The separate `observatory-private_keys` volume retains its local research key.
- The API uses `DATA_MODE=stored`, no provider credentials, local models, disabled refresh and no scheduler. The API port is bound to 127.0.0.1:18001. The bridge has masquerading disabled. This is not a host firewall. Local users with Docker access are trusted.
- The encrypted source is `~/.local/share/market-observatory/private-20261229/equity-reconciled-20261230.gcm` in Ubuntu. Its verified logical fingerprint matched on restore before granting new API access. Keep the encrypted archives and local key material. Loss of this PC or its Windows profile could prevent recovery until independent custody is complete. The backup predates the new local key, read grants and any later data changes.
- No normal restart requires a restore or build. For the current offline build only, Ubuntu can run `bash deploy/private/build-local.sh` from the repository. It depends on the cached base images, original verified WSL vector artifacts and local model directories. The API includes only pinned backend inputs on the cached dependency image. Review and update `inputs.sha256` when changing those inputs. The original candidate inventory describes the earlier application revision.

## After the December 30 provider checks

The first approval is spent. No scheduled or always-on live transport is enabled. Saved headlines are readable on Overview and News. Ask AI uses stored evidence by default. A controlled Groq trial used an isolated writer process. The dashboard service holds no model key.

**Proposed first automatic job, pending approval.** Start with one weekday news batch at 22:15 UTC using the existing timer. Require three unused free Tavily credits for each batch and paid overage disabled. The default private Compose file stays unchanged. The following settings describe a future operator override. Supply the writer role and secret separately and permit temporary Tavily connectivity only.

```ini
REFRESH_SOURCES=news,sentiment
REFRESH_EQUITIES=AAPL,MSFT,NVDA
NEWS_MAX_RESULTS=5
NEWS_CACHE_TTL_SECONDS=21600
TAVILY_DAILY_REQUEST_LIMIT=3
NEWS_DAILY_SEARCH_LIMIT=3
TAVILY_MONTHLY_REQUEST_LIMIT=72
NEWS_MONTHLY_SEARCH_LIMIT=72
YAHOO_DAILY_REQUEST_LIMIT=0
SEC_DAILY_REQUEST_LIMIT=0
REFRESH_RSS=disabled
REFRESH_TRANSPORT=disabled
REFRESH_SCHEDULE=disabled
RESEARCH_LLM_ENABLED=false
```

First verify one more three-search manual batch with the new exclusions. Confirm enough free credits for the selected monthly ceiling, counting earlier usage. After separate approval, enable the two refresh switches and opt in through Settings. Manual requests share the limits. Classify new excerpts locally. Keep Groq on demand only. Hold Yahoo until the latest bar and volume conflicts have a validated resolution. Do not activate a six-hour recurring job with the daily profile.

## First controlled refresh

The running profile has no writer or provider keys. Keep using it for stored research. Enter the local research key in Settings → Private access to use Ask AI or search filings. Open Advanced Tools in Settings for the full research workspace. News lists the newest saved excerpts for the selected company, with dates even when coverage is old. A blank list means no eligible saved articles.

**Proposed next approval, one time only.** Permit a limited refresh role on the current private copy, temporary outbound connectivity for the approved API job, and one press each of Refresh Data Now and Refresh News Now. The disabled bridge masquerade and peer-only database access need deliberate configuration for that run. Keep the serving connection read-only. Use a specific local peer mapping for the writer role or a protected local credential, with the same database and Unix socket. Grant only schema usage, required reads, inserts into stock_prices and stock_observations, price sequence usage, inserts into news_observations, and select/insert/update for financial_provider_budget, financial_provider_cache, news_usage and news_cache. No ownership, DDL, deletes or updates to price history.

- Set a unique REFRESH_APPROVAL value for this run, REFRESH_SOURCES=prices,news and REFRESH_EQUITIES=AAPL,MSFT,NVDA in an operator override only. Supply REFRESH_DATABASE_URL and the existing TAVILY_API_KEY privately. REFRESH_TRANSPORT=enabled gates dispatch. Leave REFRESH_SCHEDULE, REFRESH_RSS and model generation off. The authenticated writer consumes each action before work even on failure.
- Yahoo GET https://query1.finance.yahoo.com/v8/finance/chart/{symbol} for AAPL, MSFT, NVDA, SPY and QQQ. Cap at five logical lookups and five HTTP requests. Use daily bars, one overlap for existing equities and at most 90 calendar days for new ETFs. Require exact USD, New York timezone, NMS equities, PCX SPY and NMS QQQ ETF metadata. Append only missing completed sessions after a 30-minute delay. Record observation times at receipt and keep adjusted series, actions, listing and response hash separately. Hold the batch on a changed overlap, split affecting existing history, missing session or invalid identity.
- Tavily POST https://api.tavily.com/search for AAPL, MSFT and NVDA. Cap at three basic searches and three HTTP requests, ten candidates and up to five saved articles per company across seven calendar dates. Use NEWS_MAX_RESULTS=5. Existing cache hits avoid calls. No article downloads, Yahoo fallback, valuation bootstrap, SEC requests, paid AI, mail or workflows. Require at most three available Tavily credits with no paid overage.
- Lower YAHOO_DAILY_REQUEST_LIMIT to 5 and TAVILY_DAILY_REQUEST_LIMIT to 3. Default monthly HTTP ceilings are 400 and 500 respectively. Each HTTP operation uses a 10-second timeout and checks elapsed time while streaming. No retries, redirects, automatic pagination or extra requests. Stop on errors. Rate limits retain charges and impose at least ten minutes of cooldown. An unfinished dispatch blocks further traffic even after restart. Investigate the stored pending receipt before any operator recovery. Stop all updates in diagnostics or set REFRESH_KILL=1 to prevent new dispatches.
- Verify usage and receipts against the caps, unchanged 2,009 existing price rows and 620 missing timestamps, unique additions, complete session coverage, benchmark identities, original warnings, strict cutoffs, deduplicated source links, new prices on the dashboard and cache reuse without extra traffic. Remove temporary connectivity and override after verification. Preserve counters. The backup predates any new updates.

For later approval the same worker supports statements, filings, snapshots and sentiment. SEC requires a real SEC_USER_AGENT. The local filing and tone models require the existing model directories. Snapshot cookies and crumb each reserve their own Yahoo request. REFRESH_EQUITIES accepts up to five supported names including AMZN and TSLA. Add either to the comma-separated list and include the additional calls in the approval. The existing watchlist stays intact.

For a separately approved new listing, set REFRESH_EXTRA_EQUITY to a single symbol, exchange code and display name separated by colons, for example `AMD:NMS:Advanced Micro Devices`. Also include that symbol in REFRESH_EQUITIES, up to five equities total. Only NMS and NYQ USD equities are supported. Grant the writer watchlist insert permission only for that addition. The price batch checks identity, calendar and chart data before adding the watchlist entry in the same transaction. An inactive stock is never reactivated implicitly. Allow for a 90-day initial window and unavailable long averages.

The schedule requires separate REFRESH_SCHEDULE=enabled authorization plus a Settings opt-in. It checks weekdays at 22:15 UTC and catches up a missed run once while Docker is running. Leave it off for the initial trial.

## Next steps in order

1. Separately approve one bounded market refresh before scheduling anything. Use a dedicated writer with a single lock, one logical fetch per approved symbol, an enforced transport budget counting cookies, redirects and retries, and stop on rate limits. Verify completed sessions, action basis and observation times. Hold SPY and QQQ until the refresh verifies their metadata. Only then consider one scheduled refresh after close. The current API stays read-only.
2. Enable on-demand research separately with user-supplied credentials, a call cap and no background model execution.
3. Preserve n8n's SQLite data, configuration key and workflow IDs. Review an inactive workflow copy, verify recipients and deduplication with mocked delivery, then seek separate Gmail and schedule approval.
4. Use the [fictional demo plan](../../docs/fictional-public-demo.md) with a distinct project, empty database and no private inputs. Never publish this private API, image, key or volume.
