# Market Observatory development handoff

## December 30 independent provider checks completed, schedules off

The [private dashboard](http://127.0.0.1:18001/dashboard) runs local API image `sha256:cc7d028660ad526cda81f8ef2c32a0976190f34843dfd96276a736a99e2c340a`. The database container and volume stayed in place. Temporary socket peer grants were removed after the controlled jobs. The serving API remains stored-only without writer or live provider credentials. No automatic jobs, retries, SEC requests, article downloads, external tools, email, commits or pushes.

**Yahoo.** One new AAPL diagnostic GET with a ten-second timeout and no price write permission. Two Yahoo attempts appear in the UTC daily counter including the prior interrupted run. The captured December 30 session at Unix time 1798641000 maps to 09:30 New York. Open 342.42999267578125, high 343.17999267578125, low 338.1199951171875, volume 27,437,720. Both close and adjusted close were JSON null. Both must be positive finite numbers. The provider supplied missing values. The timezone, date alignment, parser and numeric precision did not cause the rejection. The December 18 overlap volume also changed from 146,100,300 to 146,206,200, a difference of 105,900. Do not fill missing values, change the existing volume or join through an unreviewed conflict. The original 2,009 prices and 1,389 timestamp fingerprints match, 620 gaps remain and 10,164 financial observations remain stored. The November 23 NVDA warning stands. No ETF compatibility approval or new price sessions. Two minimal captured sessions are in tests/test_updates.py. Ubuntu temporary capture /tmp/observatory-aapl-I37ASm.

**News.** Confirmed free capacity. Three Tavily basic searches, three HTTP 200 responses, one per AAPL, MSFT and NVDA. The three explicit cache checks were hits with zero additional dispatches. Fifteen distinct URLs and fifteen local tone records persisted. Six positive, five neutral, two negative and two abstained describe excerpts only. Thirteen results were generic indexes or price-page titles, so the article filter now excludes them from daily views and research without removing observations. MSFT retained one YouTube video dated December 25 and NVDA one Yahoo Finance article dated December 28. No eligible Apple headline. Source dates are provider supplied. The next rolling search excludes MarketBeat, Investing.com and YouTube to improve article yield. That change has not been tested live because all three calls were spent.

**Ask AI.** One Microsoft question routed automatically to Fundamental and News. The initial local credential pipe check failed before any dispatch. Two subsequent Groq POSTs, both HTTP 200, using openai/gpt-oss-120b with one attempt per specialist and no retries. The stored TTM period ending September 30, 2026 was stale. Independent arithmetic on the saved SEC inputs matched revenue $346.445B, 17.91% growth, $142.631B net income, 41.17% net margin and $59.957B free cash flow. News topic and excerpt validation rejected the interpretation. Preserve partial status. The one-time graph ran in a guarded worker. Its real response was replayed locally into the Overview form to verify formatting, SEC citations, and both limitations without a further call. No ongoing live browser connection to Groq. Ubuntu temporary report /tmp/observatory-msft-CrNRFO.

**Checks and next approvals.** 124 focused tests passed with the separate PostgreSQL cluster, including invalid source bars, accounting, failure isolation and research. Pending receipts, failures and subsequent job results now track the affected provider or source independently. Desktop and mobile Chromium verified the populated pages and repeated reads without increasing physical counts. The [disabled news configuration](../deploy/private/README.md#after-the-december-30-provider-checks) proposes a three-search quality check first and one weekday batch only after approval and adequate free credits. For Yahoo, next authorize one AAPL chart GET after settlement with the same overlap, ten seconds, no retries and no writes. If volume remains revised, explicitly review that single exception before any append. For live Ask AI separately approve a limited authenticated on-demand worker connection using stored public evidence, the same two-call ceiling and free-only quota. Do not turn on global live mode.

## December 30 first controlled refresh stopped at AAPL

[Private dashboard](http://127.0.0.1:18001/dashboard) remains stored-only. The first approval capped Yahoo at five logical lookups **and five physical attempts total** including any bootstrap. Used the deployed image bd208b3b… with the existing job runner and persistent meter on the permanent stock_db socket. A temporary peer role had only price and observation append, sequence usage, required reads and accounting permissions. The API connection remained read-only. The temporary worker exited and the role was removed. No persistent egress change.

On December 30 at 17:58 Pacific (December 31 at 01:58 UTC) the single AAPL daily chart GET returned HTTP 200. The expected listing, session dates and array lengths passed. The price, volume or adjusted-close check failed before the overlap check. The deployed validator discarded the invalid response without identifying the particular field or bar. No conclusion about the underlying cause is justified. Yahoo recorded one logical request, one HTTP attempt and one response, with no pending dispatch. No bootstrap, redirects, automatic retries, other symbols or replacement attempts. The single-use data approval was consumed. Do not reuse the four unused slots.

No market additions or updates. Seven equity sessions per symbol from December 21 through 30 remain outstanding. The original 2,009 price records and 1,389 observation times matched their before and after fingerprints. Still 620 missing timestamps, zero duplicate symbol/session pairs, 10,164 financial observations, no SPY or QQQ rows and no benchmark activation. NVDA November 23 remains independently unverified. Chromium verified all five pages and company switching on desktop and mobile. December 18 closes AAPL $337.76, MSFT $452.15 and NVDA $141.22 were correctly stale. RSI, price charts and annual fundamentals rendered against stored data. Settings reported the failed job, no new success timestamp and disabled controls. Navigation left all provider counts unchanged.

No Tavily, SEC, Groq or Gmail dispatch. The local Tavily key is configured but local usage cannot verify the free balance or paid-overage setting. A separate account lookup was outside scope. Pending confirmation of at least three unused free credits with paid overage disabled, hold the separate news action. The private copy has no saved headlines. The local sentiment model loaded offline, with no new articles to classify. News refresh, persistence, cache reuse and populated headline views remain unverified live.

Focused regression run passed 76 tests, with one PostgreSQL-only skip. The subsequent update suite including PostgreSQL replay and five new bad-bar cases passed 20 tests on the isolated test cluster, now stopped. Counts overlap. Source and build pins now include session and field/category diagnostics with the same strict rejection policy. The running image is unchanged. Next market approval should allow one diagnostic AAPL chart GET only, ten-second timeout, no price writes, no retries or authentication, retaining only a safe validation summary and accounting. Run the updated validator on that response. Require separate approval for the full append after the cause is understood.

**Proposed routine after successful trials, disabled.** Use the existing scheduler at 22:15 UTC on weekdays with a completed-session check. Skip unchanged bars. Run the five chart lookups after the US close and separately validate current valuation snapshots for three companies with at most five more Yahoo attempts including cookie and crumb. Check SEC submissions daily with a real contact identity, reuse metadata, refresh facts and index newly eligible filings locally. Trial on-demand Tavily first. Three companies every six hours would consume up to 12 basic searches per day or 372 per 31 days. Only schedule that cadence with verified free headroom and enforced billing controls. Run local tone on new excerpts. The existing single weekday timer does not implement independent six-hour or weekend checks. No schedules are approved.

**Separate Ask AI trial.** One user-initiated AAPL profitability question using stored public company facts only, one free-tier Groq POST to https://api.groq.com/openai/v1/chat/completions with the configured openai/gpt-oss-120b model, maximum 2,000 output tokens, 20 seconds, no retries, tools sent to provider, extra searches or background calls. Require verified free quota and no paid overage. Use the existing guarded model boundary and durable usage counters. Keep the serving mode stored, verify citations and arithmetic against local facts, and stop on any error or unvalidated answer. This is a proposal only.

## December 30 simplified private dashboard and metered refresh

[Open the dashboard](http://127.0.0.1:18001/dashboard). Reload any previously open tab. The API is running in stored mode. Docker Desktop still starts manually. The database container ID stayed unchanged across API-only replacements. No private data writes, grants, provider calls, schedule changes, model spending, email, workflow activity, migration or backup replay. The serving connection remains read-only. The API image ID is `sha256:bd208b3bb94c6616d09d25f8141fda990be04ff6424310cb70806b4f85875cc8`. The earlier API has the local tag `observatory-private-api:stored-before-simplification`. The final build used the pinned inputs in deploy/private/inputs.sha256 and cached dependencies.

Overview, Technical Analysis, Fundamental Analysis, News and Settings form the primary navigation. The shared company selector and watchlist drive the price chart, dated financial highlights, headlines and short questions. Use Settings → Private access for the local key. Ask AI uses the existing LangGraph supervisor and four scoped agents. Stored answers use deterministic evidence. Market capitalization and P/E remain unavailable without an eligible quote or clearly dated historical reference. The latest stored session for the primary equities is December 18. Missing observation times and the NVDA warning remain significant. Business and Risks searches exact filing passages. Advanced Valuation links to the existing calculators. Settings → Advanced Tools retains full research, filing explorer, screening, comparisons, portfolio and risk.

News reads deduplicated saved excerpts without a required trading session. The checked private companies had no saved news to display. The separate News Behind the Move action retains session boundaries. The rolling search reuses the original Tavily filters, persistent cache, usage limits and immutable observations. A separately enabled Yahoo RSS fallback can run once after an empty eligible result set. Local tone remains optional. No synthetic news was added to the private copy.

**Refresh implementation.** backend/updates.py owns authenticated controls and a separately configured same-database writer. The UI cannot grant provider access. backend/refresh_accounting.py reserves attempts before each explicit HTTP operation with existing budget and cache tables. It retains logical lookups, hits, HTTP reservations and completed responses across restarts. A shared job lock, single-use manual approvals, pending receipt hold, cooldowns, kill switch and opt-in weekday schedule protect dispatch. Legacy price reads no longer trigger implicit ingestion. Legacy SDK download defaults cannot dispatch. Chart data and actions are validated before an atomic append. The supported stock list can be extended through configuration following the [private guide](../deploy/private/README.md#first-controlled-refresh). SEC statements use provider caches and append-only fact versions. Recent filings reuse existing documents and local indexes. Yahoo valuation snapshots count cookie and crumb operations separately. No live provider compatibility has been established for these new transports.

**Verification.** Focused run with mocked transports and SQLite passed 215 tests with three PostgreSQL-only skips. A separate 35-test PostgreSQL and pgvector run passed including those three after setting the socket environment for the second driver. The final watchlist and control changes passed 106 focused tests. All 15 update tests then passed including PostgreSQL reservation persistence and zero-insert replay. Counts overlap. The socket-only test cluster in Ubuntu at `/tmp/observatory-test-kbYvxv` is stopped. No private test writes. Local Chromium at 1440×950 and 390×844 verified the five pages, company selection, chart and metrics, stored answers, disabled controls and filing search with an SEC source. A separate intercepted browser preview exercised mock headlines and both refresh buttons. The running API returned HTTP 200 for dashboard, health, update status and saved news. Stale coverage remains distinct from container health. No full-suite rerun.

**Next approval only.** Follow the [first controlled refresh](../deploy/private/README.md#first-controlled-refresh). Authorize limited local writer access and temporary outbound connectivity, up to five Yahoo chart GETs for AAPL, MSFT, NVDA, SPY and QQQ, then up to three Tavily basic searches for the equities within existing credits. Stop on a discrepancy. Keep scheduling, RSS, SEC, valuation bootstrap, external AI and Gmail off. Verify before any subsequent authorization. There is no writer, Tavily credential or approved egress in the current deployment. Off-device custody remains outstanding. The existing encrypted backup predates future refresh data.

## December 30 private dashboard running

**[Open Market Observatory](http://127.0.0.1:18001/dashboard)**. See the [short operating guide](../deploy/private/README.md). This decision supersedes the earlier Docker hold, firewall and custody prerequisites. The owner keeps Desktop startup manual. The two new services restart unless explicitly stopped. No sign-in settings changed. Administrator firewall changes and disconnection were unnecessary. Off-device custody remains recommended because loss of this machine or Windows profile can prevent recovery.

- Docker Engine 28.3.2. Original stock-review PostgreSQL, API, ingest and n8n remain exited with restart policy no. Their volumes remain separate. The available ingest tag differs from the original digest. No original service was used. No image or dependency downloads.
- New observatory-private DB image SHA-256 `0045550df094e0e92e8f6c0c760719223b756b7a66dddaba7591e67f154204b5` combines cached PG17.12 and verified vector 0.8.2 files. New API SHA-256 `b6842ac204b6cb376e9a2e9784a0223914f6db98acac2f9b12bc2995f4128ad2` uses the matching cached dependency layer, updated backend and local models. [Private build inputs](../deploy/private/inputs.sha256) track the stored-mode label fix.
- Authenticated and streamed equity-reconciled-20261230.gcm into the new observatory-private_data volume once. Matched the recorded normalized fingerprint before new read-only grants. Verified 2,009 prices, 1,389 times, 620 gaps, 10,164 financial observations, six documents, 930 chunks and embeddings, no benchmark import. Preserved NVDA warning and original archives. No baseline preparation or migrations repeated.
- Windows HTTP 200, stored mode, desktop and mobile-width Chromium, technical charts, fundamentals, protected filings, hybrid retrieval and provider-free research passed. Eight refresh tests passed. Previous full baseline 645. No new full run. The stored snapshot is stale, so /health correctly reports degraded. Authentication uses a new persistent local research key. Confirmed continuity after service restart and both container health checks passed. C: approximately 34.4 GiB free. No pruning.
- The next approval is a metered one-time refresh before schedule activation. On-demand live AI, n8n Gmail and public deployment remain separate. The fictional demo Compose configuration validated offline with its own data volume and disabled providers. No provider calls, emails, schedules or public deployment.

## December 30 supervised infrastructure preflight — Docker held

The owner explicitly requested that Docker stay stopped and confirmed independent custody is pending. No startup, firewall or adapter change, export, provider request, service launch or database restore. The Windows process is non-administrative. Wi-Fi carried the default IPv4 route, Ubuntu had a default route, Windows profiles and Hyper-V allowed outbound traffic by default. No live Engine accounting, writable-layer check or launchability claim. C: finished at 43.9 GiB free and WSL ext4 reported zero errors. The Docker disk stayed at 69,643,272,192 bytes with the same modification time.

[Offline inventory and administrator steps](private-infrastructure-preflight.md) record four stopped stock-review containers with restart policy no, eight unchanged configuration files, 1,330 PostgreSQL entries and 10 n8n entries including the separate config. Verified original PostgreSQL, API, n8n and separate pgvector linux/amd64 content and eight model files. Original ingest index 235d4a8b… was absent in the cold content store. Preserve the container. The pgvector image has PG17.10 compared with the verified 17.12 candidate. A pinned matching target and an upgraded API image remain outstanding. The exact Ubuntu path of automation/n8n_workflow.json reproduced the stored read-only mount alias. Today's file differs from the original API image template. Preserve n8n SQLite and key material without substituting either template.

Candidate freeze passed. The authenticated equity archive matched SHA-256 `c1f0233802a968404fd24e43ad61236e2b8691f88f3e3a0cd2ab3de7873638ee`. In-memory normalized PG17.12 archive rendering matched `a73145d1db719992fe080dc6d33b41319a599af166a6b39b1d56c75319177111`. The 35-table archive has the expected version ledgers. Do not run legacy six-table preparation on it. [224 pinned inputs](candidate-20261230.sha256) passed verification. The 645-test result remains the prior application baseline. No new financial run.

The original portable reader and [new supplemental checker](verify-recovery-supplement.py) passed locally using staged unlock material. [Owner custody steps](private-infrastructure-preflight.md#owner-custody-steps) require separate encrypted archive and unlock devices plus independent recovery confirmation. The original portable reader alone excludes the newer reconciled backups and approved manifests. Keep Docker off pending renewed approval and a supervised physically isolated window. Then verify Engine identities, ingest recovery and storage before the [cutover decision](private-cutover-proposal.md#exact-next-approval).

**Subsequent approval scope, pending prerequisites.** After owner-confirmed custody, separately authorized containment and Engine verification, and approved image pins, authorize one stored-only cutover rehearsal and switch on this host. Freeze writers and verify fresh consistent backups against the original baseline. Stop on drift or incomplete rollback materials. Create a new private network and new named PG storage outside stock-review. Restore protected roles and the authenticated equity database into an empty UTF-8 PG17.12-compatible target with vector 0.8.2 and amcheck. Verify the recorded logical digest before any target-specific grant changes, then check migration ledgers, grants, sequences, counts, market policies and application compatibility. Start only the pinned replacement API with DATA_MODE=stored, PYTHON_DOTENV_DISABLED=1, local deployment, providers disabled and outbound traffic blocked. Bind only to a verified free loopback port, proposed 127.0.0.1:18001. Verify desktop and mobile-width dashboards, denial of unauthorized access, no provider dispatch and no writes. Rehearse reverting the local endpoint and stopping the replacement without changing the old containers or volumes. Require acceptance before switching the stored-only endpoint. Keep writes gated. No original service restart, ordinary Compose startup, private .env changes, ingestion, workflow activation, mail, cleanup or deployment elsewhere. Keep transport accounting and controlled market refresh including SPY/QQQ metadata separate.

## December 30, 2026 equity reconciliation and historical policy complete

Final full suite **645 passed**, zero skips or failures, one upstream Starlette deprecation warning. This includes the earlier 629, eleven market projection tests and five new market history tests. The 172 focused checks overlap. The final full run included the revised research labels, benchmark and sentiment controls. Both technical and risk tools succeeded offline. On the December 19 cutoff each mode produced 82 evidence IDs with no cross-mode intersection. Research reports remained partial under deterministic fallback. No model or news calls.

The private guarded apply replay returned zero. Rechecked the two input fingerprints, post-reconciliation backup sidecar, candidate and independent restore after application tests. The two reconciled logical fingerprints matched. Final counts were 2,009 prices, 1,389 observation times, 620 unknown and 10,164 financial facts. No SPY or QQQ transfer. All 194 conflicts remain private. Preserve the unverified November 23 NVDA move. See [archive and insertion details](private-cutover-proposal.md#equity-rehearsal-completed).

Both isolated PostgreSQL servers shut down cleanly. Windows C: moved from 44.4 to 43.9 GiB free, private rehearsal directory 1,192 MiB, ext4 reported zero errors. Retained all archives, the independent restore and synthetic test fixtures. No Docker startup, provider dispatch, production change or workflow activation.

Next decision is [infrastructure and custody verification](private-cutover-proposal.md#exact-next-approval). Follow the [consolidated production checklist](private-cutover-proposal.md#production-readiness-checklist). Verify containment, ingest image and workflow source, recovery custody and fresh private baseline before any separately approved stored-only switch. Meter physical requests before refresh. Resolve held benchmark metadata through a later separately authorized bounded market refresh.

## December 30 historical availability and application checkpoint

`market_mode` defaults to `retrospective` for revised session analysis. `strict` filters to recorded observations at or after exchange close and at or before the analysis cutoff, before calculating indicators. Missing and superseded versions cannot be recreated. Strict is a conservative stored-data view, not a reconstruction of the historical investor feed. Technical, screener, comparison and research views expose the choice. Research evidence and cache keys identify the policy. Query-time indicators avoid rewriting any original OHLCV or legacy columns.

Offline API and Chromium checks passed on the equity restore. At the December 18 close, retrospective AAPL/MSFT/NVDA had 501 sessions each while strict retained 129 each. By December 19 05:00 UTC strict had 377 each. Both modes preserved unknown times. SMA, returns, volatility and drawdown agreed with separate calculations. Benchmark comparisons and beta were unavailable. Checked desktop/mobile fundamentals, six filings, hybrid retrieval (40 candidates per branch, five passages), technical and combined screening, and deterministic Fundamental Agent fallback (partial with zero LLM/news calls). Focused tests passed 172. The fixed 123-session backtest reproduced all 470 bytes of the repository and both archived references, SHA-256 `b1dbf19bd44f5e17bc73269d8195a2b0f6e1c9d0ce69cf7445705f4e0c5b0fa5`.

## December 30 equity backup checkpoint

Encrypted `~/.local/share/market-observatory/private-20261229/equity-reconciled-20261230.gcm` (5,334,135 bytes) passed sidecar SHA-256 `c1f0233802a968404fd24e43ad61236e2b8691f88f3e3a0cd2ab3de7873638ee`. Independent equity_independent restore on a separate PostgreSQL cluster matched the complete normalized pg_dump SHA-256 `a73145d1db719992fe080dc6d33b41319a599af166a6b39b1d56c75319177111`. Both copies passed pg_amcheck with parent and heap checks. Pilot and SEC input fingerprints remained unchanged. Local key custody still applies. This backup is outside the older portable bundle.

## December 30 equity rehearsal — insertion checkpoint

Fresh isolated equity_20261230 (OID 60183) matched the SEC restore. Both inputs, authenticated market proposal, payloads and projected digest passed. A full rollback with explicit local IDs preserved the sequence and normalized baseline fingerprint. Serializable locked insertion generated the same IDs for 248 AAPL, 248 MSFT and 248 NVDA prices plus 744 observation rows. Replay verified the exact post-state with zero changes. Totals are 2,009 prices, 1,389 timestamps, 620 unknown times and 10,164 financial observations. All original rows including the 194 conflicts survived. No benchmark or other domain transfer. The NVDA November 23 warning still applies.

## December 30, 2026 offline market review completed

The read-only projection proposes **744 equity additions** (248 each AAPL, MSFT, NVDA). Preserve 1,265 original prices and 645 timestamps. Project 2,009 stock_prices and 1,389 stock_observations, with 620 unknown times and the other 33 tables unchanged. Exclude 565 identical OHLCV payloads, 191 precision differences and three April 24 volume conflicts. Hold 1,002 SPY/QQQ rows for missing listing and currency evidence. The 3,011-row scenario is diagnostic only. No actual market records were inserted or changed.

Encrypted proposal `~/.local/share/market-observatory/private-20261229/market-proposal-20261230.gcm` has SHA-256 `ffee6ae9ee5b4d29fca0bba7b19a8ce26309fbd1de7ec85202a69e61889a5cf9`. Authenticated plaintext SHA-256 `8274f3ec7af567e988a2b70110b8a9e1cfde6668a0658eb9f26d5f1ffad52192`. Independent decryption, sidecar, record digests and projected market digest passed. The encrypted decision groups retain earlier comparisons for provenance. Only the records array describes proposed additions. Keep the local vault key and sidecar protected.

All five pilot series matched 501 scheduled US sessions each. Saved Yahoo audits showed 41 dividends, no splits and no reported fund capital gains. Preserve split-basis OHLCV without dividend adjustment. Stored equity profiles corroborate NMS, USD and New York time at the endpoint. Private per-row listing, corporate actions and revision history remain unverified. Compatibility is inferred from the profiles, price overlap and adjustment checks.

Technical and combined screens passed on read-only SQL projections. Returns, volatility and drawdown matched independent calculations. Benchmark comparisons and beta remain unavailable with ETFs held. Strict observation-time filtering passed in the review helper. Current app screens use revised session history and can show data observed after a historical cutoff. Preserve the NVDA November 23 warning. Keep strict historical claims and production release blocked pending review.

78 focused tests passed including synthetic transaction, rollback, replay and drift rejection on the separate regression cluster. One upstream Starlette warning. The last full run remains 629 passed.

Reused pilot_compare and reconcile_sandbox_20261230. Both normalized fingerprints matched before and after. Both sandbox servers stopped cleanly. C: free moved from 44.7 to 44.6 GiB. The private rehearsal directory ended at 953 MiB. WSL ext4 reported zero errors. Possible cleanup after separate review includes two unused scratch databases (about 15 MiB logical) and prior Chromium profiles (about 8 MiB). Keep the 187 MiB reusable test cluster and 47 MiB rollback cluster for verification. Logical sizes do not guarantee immediate Windows reclamation.

See the [market evidence](private-cutover-proposal.md#offline-market-review) and [exact next approval](private-cutover-proposal.md#exact-next-approval). Desktop containment, ingest image identity, workflow binding and independent backup custody remain open.

Authorize only a fresh isolated restore of sec-reconciled-20261230.gcm, authenticated proposal verification and a guarded rehearsal of the 744 listed equity prices plus 744 matching observation rows. Require pinned hashes, independent server/socket/OID checks and the unchanged pilot source. The current transaction helper accepts temporary synthetic fixtures only. Review a dedicated isolated runner before using any real rows.

Freeze writers and lock tables in a serializable transaction. Abort on any overlap, unexpected source, dependency, trigger, sequence, payload, timestamp or baseline discrepancy. Generate local IDs and leave new derived fields null. Require full rollback proof on a disposable copy, then an explicitly approved isolated commit, exact pre-existing row preservation, projected counts and digest, zero replay, cutoff and dashboard checks, encrypted backup and independent restore. Sequence advances can survive rollback. Use a fresh restore for exact reversal. Exclude all benchmark rows, overrides, timestamp repairs, corporate-action writes, provider calls, original services and production cutover.

## December 30, 2026 isolated SEC reconciliation completed

The [execution record and next approval](private-cutover-proposal.md#exact-next-approval) supersede the pending SEC decision below. Only a fresh restore of upgraded17.gcm received SEC rows. The runner pins the pilot plan to reconcile_sandbox_20261230 (OID 58047 for this run) to preserve the occupied fictional sandbox.

The read-only dry run proposed 14,211 rows. A forced rollback after the full insert reproduced the migrated baseline fingerprint on a separate read. The serializable transaction then committed exactly 14,211 rows and explicit replay inserted zero. Added 3 financial companies, 210 accessions, 10,164 observations (62 interest expenses), 6 documents, 106 sections, 930 chunks, 1 embedding model, 930 embeddings, 930 lexical entries, 1 corpus version and 930 memberships.

All 35 table digests matched the approved result on both copies. The 24 unaffected tables retained all private records including 1,265 prices, 645 observation times, 620 gaps, caches, counters and delivery history. No pilot operational state transferred. Original PostgreSQL and n8n files including credential storage matched the frozen inventory. The recovery pilot stayed stopped. Both restored inputs retained their logical fingerprints. Foreign keys, pg_amcheck, raw document, text and chunk hashes and all 930 model-linked 384-dimensional corpus members passed. All 99 NVDA facts retained null acceptance times and their later availability cutoffs.

Offline Chromium passed overview, technical charts, desktop and mobile Fundamental Analysis with SEC citations and filing navigation. Annual / quarterly coverage was MSFT 50.88× / 52.78× and NVDA 503.42× / 194.29×. AAPL stayed unavailable. No current market snapshot, market cap or trailing P/E was supplied. All six filing section requests succeeded. AAPL hybrid search returned five passages from 40 lexical and 40 semantic candidates. Annual coverage ≥50 screened in MSFT and NVDA. Both MSFT Fundamental Agent tools succeeded with zero LLM or news calls. The deterministic fallback reported 40.31% and 36.15% margins with overall status `partial` because model analysis was disabled. Separate disposable regression cluster passed 93 focused tests and 629 full-suite tests with one upstream Starlette deprecation warning per run.

Encrypted backup `~/.local/share/market-observatory/private-20261229/sec-reconciled-20261230.gcm` (5,312,576 bytes) passed its SHA-256 sidecar `c7370ceb0de11fec971ae12dd10c4434c9820017818496d20f021e5d975e1874`. Independent restore into `sec_independent` on the second cluster matched normalized dump SHA-256 `e79e10e2e1f94eb71799c4b3be39b6725f69b099290f4dc465ebdaf551039d2d`. The earlier portable package excludes this backup and the proposal. Retain local key custody and both sidecars.

Both isolated servers shut down cleanly. Rehearsal and test databases remain on disk, including unused scratch databases sec_regression and baseline_preflight_sec. Windows C: went from 38.6 to 38.2 GiB free. The private rehearsal directory ended at 952 MiB. WSL ext4 reported zero errors. Docker stayed stopped. Verified outbound isolation for Desktop, ingest image identity, original workflow mount resolution and independent off-device custody remain open. No cutover or provider permission. Next approval would cover only offline market compatibility and a dry run on fresh copies for 194 conflicts and 1,746 pilot-only sessions.

## Read-only reconciliation analysis completed

Only restored copies were compared. No real merge or runner dry run against real records. The [sanitized review and approval boundary](private-cutover-proposal.md#reconciliation-review) supersedes the earlier proposed comparison. The post-backfill archive and migrated private export passed checksum and logical identity checks. Source and destination fingerprints remained unchanged after inspection. The isolated PostgreSQL server shut down cleanly. Docker remained stopped.

Of 759 common sessions, 565 matched on OHLCV and 194 differed. No common session matched on both OHLCV and observation time. Keep all 620 private timestamp gaps, including the 194 differences. No price changes. The proposed first phase adds only 14,211 SEC and index records to 11 empty tables, including 10,164 facts and 930 vectors. Preserve the later availability of 99 NVDA facts with missing acceptance times. All market additions, Yahoo snapshots, news and sentiment are deferred.

The final private manifest is `$HOME/.local/share/market-observatory/private-20261229/sec-proposal.gcm`, SHA-256 `b39fb58cb69f6991ee7f7c621199f9a987bd0f4060858e8d1f2525f92932d5bc`. Retain the superseded reconciliation-v1.gcm but do not use it for approval. Only the final proposal's authenticated plaintext digest `0c168ce4ab46f2c11d0d704e54084286d55277876af32457cb37fb3c8c169b46` identifies the proposed scope. The previous portable package predates these files. Protect the new envelope separately with its checksum and retain local key custody.

scripts/reconciliation_evidence.py defines the comparison format and scripts/reconcile_sandbox.py implements dry run and explicit application. Fictional runner tests plus fundamentals and screening passed 66 tests with one upstream warning. Historical 616-test baseline unchanged, no new full run. C: ended at 45.8 GiB free, private rehearsal directory 701 MiB. Existing Docker isolation, ingest image, workflow binding, independent custody and production readiness gates remain open. Next approval covers a new isolated SEC-only sandbox and exact-manifest verification, controlled insert, replay and rollback checks only.

## Controlled preflight and portable recovery

**Offline work passed. Docker startup blocked by outbound policy.** Windows and Hyper-V permit outbound traffic by default, WSL has a default route, and this session lacks administrative rights to establish verified host-wide isolation. Desktop and Engine stayed stopped. CLI 28.3.2 and Compose 2.39.1-desktop.1 available. Original containers and volumes matched the encrypted capture and restart policies remained no. No source startup or observed workflow or ingestion changes. Engine event history and reclaimable storage unavailable. All four saved container configurations matched. Verified amd64 layers for PostgreSQL, API, n8n and the separate vector image. Ingest image and original workflow bind source remain unresolved. All eight model files passed hash checks. See [infrastructure findings](private-cutover-proposal.md#controlled-preflight-results).

The portable recovery envelope passed isolated Linux decryption using the staged unlock material. **Owner action required** — [export and test the independent unlock file](private-cutover-proposal.md#portable-recovery-and-custody) on separate trusted storage while Windows DPAPI is available. Neither the archive set nor its unlocking material has left this machine. Do not treat staging as off-device custody.

Packaged scripts/prepare_private_baseline.py and tests/test_private_baseline.py. Ten focused cases passed against a new disposable source17 restore, including rollback after the first DDL, drift refusal, identity and repeat checks. The command created exactly two empty tables and then returned a no-op. Standard application 1–4, checkpoint 2, corpus 1 and index 2 setup passed twice with vector 0.8.2. Original six tables, owners, grants and sequence matched the prior 5cdd26da… fingerprint. The 616-test full-suite result below is historical and was not rerun. The isolated server shut down cleanly. No original database, pilot or private configuration changes.

C: healthy, approximately 46.1 GiB free, no ext4 errors. Private rehearsal directory 629 MiB, previously 620 MiB. Docker disk size and timestamp unchanged. Keep all backups, keys and copies. No cleanup performed. Review old test images only after resolving Engine accounting. Shared layer size is not reclaimable space.

**Next separate approval** — [pilot comparison only](private-cutover-proposal.md#decisions-still-required), using frozen archives on isolated copies and an encrypted proposed manifest. No reconciliation was run. Production cutover, merge, external calls and workflow activation remain outside scope.

## Private rehearsal status

**December 29, 2026 Pacific — isolated rehearsal completed. No production cutover.** Docker stayed stopped, the source disk size and modification time remained unchanged, and both isolated PostgreSQL clusters shut down cleanly. The recovery pilot's post-backfill archive checksum passed. No pilot comparison, private .env edit, external request, mail, schedule, deployment or cleanup occurred.

See the [separate cutover, reconciliation and rollback proposal](private-cutover-proposal.md). The next decision is controlled infrastructure preflight and independent key custody. Production needs a separate target-specific approval and a reviewed release of the six-table preparation. Confirm the original ingest image, workflow bind and any writable-layer dependencies. Container configurations and image identities were preserved. Images and the entire virtual disk were not exported. A production image restart and n8n service startup remain untested.

C: ended healthy with about 46.6 GiB available, down from 48.2 GiB. The rehearsal directory used 620 MiB, including approximately 15 MiB of encrypted archives, 182 MiB of recovered cluster storage and 47 MiB for the fresh rollback cluster. The rest of the host change is unattributed. Private working copies remain unencrypted in owner-only WSL storage. Backups and keys remain local and require separate off-device recovery protection. No cleanup approved. After signoff review the 2.5 MiB browser profile and 374 MiB extracted runtime first. Keep database directories, logs, scripts, keys and archives. The runtime directory contains both database clusters and must never be removed wholesale.

## Private rehearsal — independent rollback

On a fresh PG17.12 cluster with a distinct system identifier, no TCP listener, matching UTF8 and en_US.utf8 collation and an alternate bootstrap administrator, restored roles17.gcm then source17.gcm into a template0 database owned by the recovered role. Role attributes and stored authentication verifier matched privately. The full logical SHA-256 was `5cdd26daed8e128d7340926cbd728ec4f8caaf0cd7748724333b49d237fac7c8` on the original recovered copy, rollback_check and the fresh cluster. This hashes 17.12 pg_dump plain output with only randomized restriction lines excluded. The candidate and upgraded_check matched `5b2ef36d787eb1254e8e8c4cb9f5bdde316a8ff5c90fac5c6802c58620268619` again after application tests. initdb warned that the isolated runtime lacks the locale listing program. Database collation and ctype were explicitly verified. n8n restoration evidence follows below. This proves data-level rollback. Original image restart and production rollback remain untested and unauthorized.

## Private rehearsal — offline application verification

Stored-mode candidate access used read-only SQL transactions. The API served the dashboard and technical series for five symbols. Fundamentals correctly showed unavailable. No synthetic financial statements, sentiment articles or portfolio holdings were added. Verified vector infrastructure, checkpoint reader, portfolio key denial and authorized empty list, filing access, stale eligibility, sentiment history and rejection by the public marker check. Portfolio FIFO and checkpoint resume were exercised on fixtures because the private source had neither ledger. Browser verification passed overview, technical chart, unavailable fundamentals and mobile width with only loopback GET and the read-only sentiment history POST allowed. No external attempts. A GET-only first check blocked that local POST.

The first suite hit read-only transaction errors on twelve fixture tests. After configuring the disposable regression database for writes, the entire suite passed **616 tests**, zero skips, one upstream warning in 101.45 seconds. Private inactive-review.json uses environment references only. GET /ai-summary/latest?eligibility_only=true uses X-Research-Key from RESEARCH_API_KEY. POST /notifications/claim and /notifications/complete use X-Notification-Key from NOTIFICATION_API_KEY. Distinct throwaway headers passed authorization and wrong-key checks. Empty invalid request bodies prevented any notification action. No workflow import or secret deployment.

## Private rehearsal — n8n

Restored n8n.gcm plus the separately unwrapped config twice into memory. All ten filesystem entries matched across restores. No SQLite sidecars. For SQLite deserialize only, changed WAL mode flags in memory with network isolation. Integrity and foreign-key checks passed. Three inactive workflows, one Gmail credential, two linked workflows. The preserved key successfully decrypted the credential into nonempty JSON in memory. No secret output, OAuth check, mail, workflow activation or n8n service startup. The existing workflow definitions remain incompatible with current authorization. Restore original config and SQLite together before any approved replacement workflow review.

## Private rehearsal — migration checkpoint

The isolated candidate needed two empty tables before the standard migration. The private prepare2.py verified all six source definitions under lock and created only watchlist and price_history_state from frozen v001 metadata. It ran the existing upgrade in the same transaction. A forced rollback reproduced the six-table state. A committed run and repeat upgrade passed revisions 1–4. This preparation is specific to the observed schema and still requires review before production. No production migration code changed.

The temporary PG17.12 runtime accepted the existing local vector 0.8.2 binary and a cosine-distance check. The candidate passed amcheck, checkpoint revision 2, corpus revision 1 and financial index revision 2. Checkpoint and filing setup passed twice. The separate checkpoint setup uses autocommit. Do not assume the whole sequence is atomic. No pilot data, seeds or invented availability timestamps. All six source table contents and original sequences matched. New financial observations, classified news and portfolio tables are empty. The upgraded17.gcm archive (SHA-256 `ef5be2e060e91a75e0898c369aba7d3993ae7c85d863b18dd6e1180e86bf598c`) restored independently to upgraded_check. All 35 table exports and the full normalized logical fingerprint matched.

## Private rehearsal — recovery and logical backups

The source disk stayed offline. Local image layers verified by digest supplied PostgreSQL 17.12. Recovered the cold copy in a private network and mount namespace with the archive's UID/GID 999 mapping, Unix socket only, default read-only. Copied PID 1 was systemd, no matching PostgreSQL owner or socket existed, and the copied PID file was retained outside PGDATA. Redo completed at 0/10E2B9D0 with a zero-length WAL end marker, then a successful checkpoint. No prepared transactions, invalid indexes or unvalidated constraints. Page checksums disabled. Candidate pg_amcheck with parent and heap coverage passed.

stock_db has six unversioned public tables. Counts were 1,265 stock_prices, 645 stock_observations, 19 news_cache, 2 news_usage, 30 research_cache and 1 alert_deliveries. All timestamps joined prices, 620 prices lacked a matching observation timestamp. No structured financial, filing, sentiment, checkpoint or portfolio tables. Only plpgsql installed. No personal payloads inspected. The six tables passed the frozen baseline verifier. Missing watchlist and price_history_state prevent ordinary upgrade without an explicit preparation step.

The 17.10 client included changing pg_attver metadata. The matching 17.12 client produced identical logical fingerprints across stock_db, candidate and a fresh rollback_check database after excluding randomized restriction lines. Prefer source17.gcm (SHA-256 `a91c755b089d7cbcef3acb8af1888f1a7dade05b33b5d380656b736a6660b4ff`) and roles17.gcm (`de91bb06808798e86d60ee3d8a4292c333ccddad3125a34f3e45ab03cdecf962`). The initial logical.gcm and globals.gcm remain preserved. These database restores used the recovered cluster's existing roles.

## Private rehearsal — cold preservation

December 29 Pacific. The owner authorized cold backups and isolated rehearsal only. The historical inventory proposal below is superseded. Desktop stayed stopped. C: had 48.2 GiB free, Ubuntu ext4 recorded zero errors. A temporary read-only view of the stopped Docker disk returned identical source contents and metadata twice. Four stopped container configurations and host configurations matched. No external tablespaces found. Archived numeric ownership, modes, timestamps and content for 1,330 PostgreSQL entries and 10 n8n entries including its separately protected config. Decryption and extraction comparisons passed.

In Ubuntu use `B=$HOME/.local/share/market-observatory/private-20261229` and `K=$HOME/.local/state/market-observatory/keys-20261229`. Owner-only directories. AES-256-GCM archives use a 12-byte nonce prefix and the basename without .gcm as authenticated data. Verify individual SHA-256 sidecars, then authenticate with the private vault.py helper. Windows CurrentUser DPAPI protects archive.dpapi and the separate n8n-config.dpapi tar in K. Both unwrapped successfully. Restore the latter alongside n8n.gcm before use. This is same-machine recovery dependent on the Windows account. Independent encrypted off-device escrow remains pending. Keep all archives, key files and recovery scripts out of Git.

| Cold artifact | SHA-256 |
| --- | --- |
| postgres.gcm | `a4b4938891b316a3f13db92dbf1db47eb1c5cab1cda3a134a39db3d2a74130d0` |
| n8n.gcm | `6bc9b2bf0670e98c3d223fb8d974c495e24cbef72e4503c07f6fc67759851edf` |
| config.gcm | `d7700504ec276c8f97b69eb640d6e90a23de0dddf8bc57bf29be12169a1b3482` |

## December 29 private Docker inventory

**Offline inspection complete. Live verification blocked.** Docker Desktop and its WSL distribution were stopped. No Engine pipe was available. CLI 28.3.2, context `desktop-linux`, Compose v2.39.1-desktop.1. Engine and Desktop build versions remain unverified. The saved containers carry Compose 2.39.1 labels. No startup, backup, private change, migration, data reconciliation or external request occurred.

Windows C: healthy with 49.3 GiB free (previously 47.4). Ubuntu ext4 mounted read-write, 920 GiB virtual free, zero ext4 errors and no kernel I/O errors found this boot. The host limits growth. Inspected the stopped Desktop data disk through a temporary read-only QEMU view and read-only filesystem tools. The view detached and disk size and modification time stayed unchanged. Saved configuration describes intended bindings and last recorded exits. No ports are verified live.

### Observed source

Compose labels identify **stock-review**, distinct from the older ai-stock-intelligence-platform project and fictional demo. Four containers, all stopped, restart policy `no`, network `stock-review_default`, all published TCP ports bound to 127.0.0.1. Runtime network driver, subnet, aliases and endpoint reachability need Engine confirmation. No saved migrate container. No persistent mounts on API or ingest.

| Container and ID prefix | Exit | Image and immutable SHA-256 | Host → container | Storage |
| --- | ---: | --- | --- | --- |
| stock-review-postgres-1 / 747bc51d6a21 | 255 | postgres:17 / `87c8b42f423b45d5247e6aa8fdb2e7762fec164c68a50fe3eb07e7bfcaf4dbcf` | 15432 → 5432 | stock-review_postgres_data → /var/lib/postgresql/data RW, 63.66 MiB |
| stock-review-api-1 / da3ecbc55ee6 | 255 | stock-review-api / `79b1870866bdd3ad8cb41eb9c380d4b5f0fd4cf04d51451b67ea765287a5a44a` | 18000 → 8000 | none |
| stock-review-ingest-1 / 229f9d212f0e | 0 | stock-review-ingest / `235d4a8bee0aefb5a513fb2d236c8c9a3449052c20cbcde618c37745cc3c2bee` | none | none |
| stock-review-n8n-1 / 937640e958ab | 0 | docker.n8n.io/n8nio/n8n:2.49.5 / `c349b24d6e242b4ea14d75e6f1a90c50e348cf4b1c4512b4a0a50219ead6533d` | 5678 → 5678 | stock-review_n8n_data → /home/node/.n8n RW, 2.94 MiB plus read-only bind at /workflows/ai-stock.json |

- **Do not start the stack.** Both app containers have live data mode and news enabled. Both target `postgres:5432/stock_db`. The API layer declares 0.2.0, also used by the current checkout, but lacks the current eligibility-only path. Its version string cannot establish parity. The ingest image ID survives in container metadata but the matching local content manifest could not be resolved. Confirm image availability and rollback artifacts before any changes.
- PG_VERSION is 17. Image package 17.12-1.pgdg13+1. No vector.control or vector.so found in the PostgreSQL image layers. Installed extensions or writable-layer additions remain unverified. A residual postmaster.pid and exit 255 warrant crash recovery precautions. Do not remove the file or start the source. No SQL ran. Database identity, owners, actual schemas, table counts, installed extensions and migration ledgers remain unknown. The pilot's 10,164 observations are unrelated to the private count.
- n8n uses local SQLite. No SQLite sidecars were present. For inspection only, the WAL header flags were adapted in memory for an isolated query-only SQLite connection. Quick check passed. Three workflows, all inactive, each with schedule, API latest-summary and Gmail nodes. Two reference the single Gmail credential record. One has claim and complete. None contains eligibility_only or the current research and notification headers. A local encryption key exists in the volume config. Independent key custody, decryptability and OAuth validity are unverified. No credential was decrypted or tested. New York timezone. Only n8n has the recipient setting. Both API and n8n lack configured research and notification keys. The original host bind source needs confirmation.
- Preserve workflows and IDs. For later review use a separate inactive copy of the current workflow with the existing credential reference, matched recipient, separate matched secrets and the [eligibility, claim and acknowledgment protocol](operations.md#manual-mail-test-and-later-activation). Validate with mocked delivery only, no redirects or Gmail retries. No import, OAuth refresh, mail or activation authorized.

### Storage and retention

Desktop data VHDX 64.86 GiB, auxiliary disk 131 MiB. The unchanged disk was measured earlier at 11.30 GiB compressed content, 45.10 GiB shared snapshots and 6 MiB dedicated BuildKit metadata. Cache layers can also live in the shared stores. A sample of 14 resolved image manifests totals about 2,287 MiB compressed, only 1,423 MiB by distinct layer digest. This overlaps the disk totals. **No reclaimable Docker bytes confirmed.** Engine disk usage, build cache references and exclusive writable layer sizes remain pending. Removing a tag may free nothing on C:.

- Keep the four private containers, both volumes, bind source, image identities and all rollback inputs. Retain market-fictional-20261211 API, ingest, migrate and PostgreSQL for public isolation tests. Its three app images share their compressed layers. Its API and PostgreSQL had stale running flags on disk despite the stopped Engine. Preserve market-optional-models-20261211 and WSL bge, sentiment and Python environments for offline model tests. Keep market-vector-20261211 and its pgvector 0.8.2 PG17 image for rehearsal comparison. Confirm the actual patch level before use.
- Review stopped stock-news-check, fundamental-check, valuation-verification, portfolio-demo, observatory-ux-review and ui-verify-20261218 app containers and corresponding project API/build images only after confirming fixture retention, rebuildability and shared references. Keep database volumes, private and pilot archives, test databases and restore evidence. Consider unused build cache only after Engine accounting. No pruning approved. The earlier 7.22 GiB Windows pip HTTP estimate remains a separate cleanup option.
- Budget **10–15 GiB additional host space** for a volume-level rehearsal. Allow 1 GiB for encrypted source archives, manifests and logical dumps, 2 GiB for recovery, candidate and rollback data plus WAL, 5–10 GiB for verified image exports and candidate layers, and 2 GiB for work files. These are planning allowances based on 66.6 MiB of volume data. Confirm actual image export sizes, external tablespaces, bind files, destination encryption and capacity first. Leave at least 20 GiB host headroom as a planning margin. A whole-disk copy would exceed current free space and include unrelated projects. Use separate storage if needed.

### Next approval and isolated rehearsal plan

**Next approval requested, not granted** — authorize encrypted cold backups of only the identified stock-review volumes, relevant writable-layer changes, workflow bind, configuration, image and key recovery material, followed by isolated PostgreSQL recovery, logical backups, migration and rollback rehearsal on copies only. Specify an encrypted destination and key custodian. Include controlled isolated candidate startup with outbound traffic blocked. Keep source containers stopped. Any required Desktop or source startup needs explicit separate approval and a reviewed restart and network isolation plan. No cutover, pilot merge, provider access, n8n activation, OAuth or email.

1. Recheck IDs, image availability, binds, external storage and free space. Confirm all writers and automation remain stopped and the disk stable. Archive PGDATA including WAL and all tablespaces, n8n SQLite with any sidecars, binary files, workflow state, config and permissions at one frozen point. Preserve role and application secrets and the encryption key separately under restricted encryption. Retain image artifacts and configuration needed for exact rollback. Check SHA-256 and restore-test before relying on any archive.
2. Restore into isolated new storage under the exact source binaries. Permit normal WAL replay on the copy only. Stop on corruption or recovery errors. Verify identity, socket, recovery completion and logs. In read-only transactions inventory databases, roles, owners, grants, extensions and versions, schemas, tables and ledgers. Count market prices and revisions, financial observations and accessions, news and sentiment, research checkpoints, filing documents, sections, chunks, vectors and portfolios if present. Record absent versus empty separately. Keep financial and ownership fingerprints private. Take protected globals and custom logical dumps from the recovered isolated clone, checksum and restore into another fresh target.
3. Stay on PG17 at verified 17.12 or a compatible later patch. No major upgrade indicated. Provision compatible vector 0.8.2 binaries before restoring any dependent objects. Review extension creation and ownership separately on the candidate. Never attach replacement binaries to source data. Verify baseline equivalence first. Run application revisions 1 baseline → 2 financials → 3 news and sentiment → 4 portfolios, applying only missing revisions. Stop on partial, unknown or divergent schemas. Then review the separate checkpoint ledger and serializer through revision 2, preserving IDs and retention. Review optional filing corpus before index setup in explicit schemas. Run twice and require zero second-pass changes.
4. Compare original hashes, financial provenance, accepted timestamps, price history, news labels, checkpoint ownership and authorized unexpired replay. Verify portfolio ownership, transaction IDs, idempotency, FIFO cost, cash and holdings privately. Check access denial, stored dashboard, health, stale-data behavior and offline fixtures. Validate n8n state and key recovery offline without external calls. Keep the pilot separate. Any later reconciliation needs a distinct approved staging diff by listing, session, currency, provider revision, SEC accession, tag, period, unit and source hash. Quarantine conflicts. Exclude private identities, portfolios, execution state, credentials, caches and budgets.
5. Dump and restore the upgraded candidate separately. Prove rollback by restoring untouched original archives with original images into another isolated environment and repeating baseline checks. On failure stop candidate writers and preserve evidence. For a future separately approved cutover freeze writers again, account for deltas and retain the frozen original. Roll back only after preserving and reconciling any post-switch writes. Never run down migrations over the source.

## Cached interest backfill completed

**December 29, 2026 Pacific. The one-time authorization is closed.** The WSL recovery pilot now contains **10,164 distinct financial observations**. Do not rerun the insert or the original rehearsal. Older counts below describe historical snapshots. The separate Groq follow-up database and its archived reports retain their original inputs.

### Recovery and verification

- Windows reported low-space shadow-copy failures. Ubuntu logged completed ext4 journal recovery. The current filesystem was read-write with zero recorded ext4 errors. A private checksum file passed write, sync and read-back. The interrupted checksum sidecar and verifier files were empty and remain untouched.
- A verified cold archive preserved the stopped pilot cluster. PostgreSQL 17.10 replayed WAL through the last complete commit at `0/3FD22330`. The zero-length record at `0/3FD22358` matched the end of the written WAL page. Recovery and its checkpoint completed. No other client sessions, prepared transactions, waiting locks or invalid indexes were present. Page checksums were disabled and the installation lacked the amcheck extension. Verification used logical exports, ordered observation scans and separate restores.
- Confirmed `market_pilot_20261218_recovery` on the original peer-only socket `$ROOT/socket`, port 55491, with no TCP listener. Schema, sequences and all 46 tables matched the pre-write backup on both the pilot and the interrupted restore `interest_before_20261229_0644`. The 10,102 original rows matched byte for byte in sorted COPY output. The cached payloads regenerated the complete approved manifest, including filing provenance and availability boundaries.
- The recovered rehearsal and then the pilot each returned 62 IDs on the first insert and zero on conflict-safe replay inside one locked transaction per database. MSFT added 14 quarterly, 8 YTD and 6 annual observations. NVDA added 16 quarterly, 12 YTD and 6 annual observations. All original rows and every other table remained unchanged. No provider calls, schema changes, private migration or Docker service start.
- Independent operating income divided by same-period interest in USD millions agreed with the stored reports. MSFT FY 155,237 / 3,051 = 50.88× and quarter 45,915 / 870 = 52.78×. NVDA FY 130,387 / 259 = 503.42× and quarter 77,520 / 399 = 194.29×. AAPL remained unavailable. This adds no newer filings and leaves the NVDA TTM discrepancy unresolved.
- **95 focused tests passed** across fundamentals, screening and valuation with one upstream deprecation warning. Read-only Chromium verified annual and quarterly coverage, disclosures, source links and layout for all three issuers at 1440 and 390 pixels. No external attempts, HTTP failures or JavaScript errors. Dashboard and pilot server stopped cleanly.

### Private recovery evidence

In Ubuntu, `ROOT=$HOME/.local/share/market-observatory/pilot-20261218`. Keep all evidence in `$ROOT/interest-20261229-0644`. The original backup matched the supplied checksum. The post-write archive restored into a new `interest_after_20261229_0644`. Its full logical export matched the pilot and decoded dump after excluding randomized psql restriction lines.

| Artifact | SHA-256 |
| --- | --- |
| `before.dump` | `933079c6492c4aaf3c3b1ebeaef8297a3c6357176cc4989c09d22ec172a5a8d6` |
| `after.dump` | `d100edab38472650af390781b77c40e20f32d643e8f07b72d209cadff1d3a7cf` |
| `cluster-before-start.tar.gz` | `dcc0908c66a7a1e99f819b698003edfcbd41b4a44403c61aa97607ca8e57034f` |

Use the [read-only verification procedure](operations.md#cached-interest-approval-boundary). For this WSL installation export `LD_LIBRARY_PATH="$ROOT/pg17/lib"` before sourcing any stored helper. The system libpq could not load the PG17 client. The earlier temporary Playwright installation was absent after restart. The private dashboard check used the cached Chromium binary.

### Storage review

At verification C: had about 47.4 GiB available, down from 52.4 GiB at preflight. WSL reported 919.7 GiB free inside the virtual filesystem. Host capacity limits growth. Recently modified Windows temporary files totaled about 3.1 GiB, but the full change in free space could not be attributed. No cleanup was performed.

| Area | Measured usage and retention |
| --- | --- |
| Python caches | Windows pip 7.26 GiB, including 7.22 GiB HTTP data. WSL pip 0.1 MiB and uv 499.5 MiB, of which about 52 MiB had a single link. Clearing caches can remove offline installation options. |
| Test and browser files | No prior virtual environment found in Ubuntu /tmp. Pytest temporary output 3.7 MiB, new browser profile 5 MiB, previous private review images about 1.4 MiB. Retain cached browser binaries (700 MiB) and the Windows and WSL environments (360, 447 and 54 MiB). |
| PostgreSQL | Previous dry runs 291.5 MiB, restores 213.8 MiB, upgrade rehearsals 30.2 MiB, old interest rehearsal 41.5 MiB and test database 19 MiB. The two current interest verification databases total 82.4 MiB. Keep all databases pending separate review. |
| Backups | 15 logical dumps total 121 MiB plus the 399.4 MiB cold archive. Preserve all backups. |
| Docker | Stopped data disk 64.86 GiB. Read-only filesystem accounting found 11.30 GiB in containerd content, 45.10 GiB in shared overlay snapshots and 6 MiB in the dedicated BuildKit directory. Build cache may share layers with images. These are allocated amounts, with unknown reclaimable space. No daemon start, volume inspection or project inventory. |

The first cleanup candidate is Windows pip HTTP cache after confirming offline dependency needs. WSL space freed internally may not return directly to C:.

The subsequent [offline inventory](#december-29-private-docker-inventory) supersedes this checkpoint's pending inventory decision.

## Targeted Groq verification

**December 28 Pacific, December 29 UTC. Authorization closed.** Preserve the original recovery pilot and archived reports. Do not rerun either Groq CLI, repeat a question, reset counters or start live services. No other providers or permanent-application stages are authorized.

### Matched evaluation

Compared the identical six saved requests at 2026-12-19 16:24 UTC using stored revisions through the December 18 close. The December 19 pilot also included a completed NVDA risk case with four accepted findings and 1,691 tokens. The seven-case baseline was two completed, four partial and one deterministic fallback, 25 accepted and seven rejected. The matched six exclude that risk case. Count the old news report as fallback despite its raw partial status. The length-limited response had no assessable findings.

| Question | Outcome before → after | Accepted/rejected before → after | Calls before → after | Tokens before → after | HTTP seconds before → after | Workflow seconds before → after | New server details |
| --- | --- | --- | --- | --- | --- | --- | ---: |
| AAPL technical | Partial → completed | 2/2 → 4/0 | 1 → 1 | 2,766 → 2,752 | 1.389 → 1.257 | 2.30 → 2.62 | 0 |
| MSFT financial | Partial → completed | 2/2 → 4/0 | 1 → 1 | 3,799 → 3,505 | 2.695 → 2.008 | 3.62 → 3.50 | 1 |
| NVDA teaching DCF | Partial → completed | 1/1 → 4/0 | 2 → 2 | 2,200 → 4,520 | 1.359 → 2.177 | 2.21 → 4.21 | 0 |
| MSFT news | Fallback → partial | 0/truncated → 1/3 | 1 → 2 | 4,999 → 4,067 | 3.816 → 2.042 | 4.06 → 3.37 | 4 |
| AAPL comprehensive | Partial → partial | 13/2 → 14/2 | 5 → 5 | 7,581 → 15,971 | 4.865 → 6.927 | 67.95 → 77.35 | 3 |
| AAPL filing | Completed → completed | 3/0 → 4/0 | 2 → 2 | 5,399 → 6,736 | 2.519 → 2.388 | 2.82 → 4.72 | 0 |
| **Matched six** | **1 → 4 completed** | **21/7 → 31/5** | **12 → 13** | **26,744 → 37,551** | **16.643 → 16.799** | **82.97 → 95.78** | **8** |

Four workflows completed and two remained partial. All six had validated model contributions. Acceptance rose from 21/28 (75%) to 31/36 (86.1%). This measures selection admissibility against the application predicates. It cannot establish independent AI accuracy, completeness or causal improvement from a single run. All five rejected selections failed the news excerpt/topic check. The precise failure within that combined predicate is unknown. No rejected text or model reasoning retained. The eight server details, margin display and mixed comparison receive no model credit. The four multi-call cases had validated model ordering. Synthesis orders server-rendered findings and cannot invent new commentary. Workflow times include local retrieval and within-workflow pacing, exclude waits between questions and exclude the blocked repeat. The old filing duration covers only the resumed segment.

### Question coverage and limitations

- **AAPL technical.** Mixed pivot structure, RSI14 45.3614, 8.7273% above SMA200 and 0.1865% below EMA12 all survived model selection. Wilder smoothing and SMA recomputed from stored closes agree. This answers the indicator question. The period and directions matter more than a single trend label.
- **MSFT financial.** Both FY2025 and FY2026 net margins selected, along with 17.7887% sales growth and 1.2303 current ratio. Independent annual net income divided by revenue gives 101.832/281.724 = 36.1460% and 133.749/331.839 = 40.3054%, up 4.1594 percentage points. The application supplied the $331.839B revenue observation. This covers net margin, without an exhaustive model comparison of every margin. Both single-call reports used server ordering.
- **NVDA teaching DCF.** Both conditional $95 and −5% selected. Flat $100 FCFF at 10% gives $1,000, plus $20 cash less $70 debt, divided by ten shares. The reference is hypothetical $100. The other two selected fiscal observations are extraneous to the calculation. The displayed gap is numeric with a conditional caveat. The model did not derive or explain the bridge in prose.
- **MSFT news.** No truncation. One negative excerpt label survived. All three proposed event selections failed the excerpt/topic predicate. Two supported headlines (AI investment and index earnings, and opinion on AI adoption and spending), coverage of 11 and signed index −1/11 came from the application. Stored labels were 3 positive, 4 neutral, 4 negative. Neither model headline coverage nor a company-specific conclusion follows from those labels.
- **AAPL comprehensive.** Validated ordering across all four domains. Technical, fiscal and risk selections plus two tone observations survived. Two event selections failed the same predicate. The server added the unavailable historical P/E, one supported assembly headline and coverage of nine. The server also flagged FY sales growth +15.0598% alongside 21-session relative performance −3.7831 points vs SPY, with two citations. Different windows can coexist. Zero like-period contradictions. Independent AAPL calculations gave 22.6602% annualized volatility and 0.5116 beta over 60 returns and −8.9167% drawdown over 21 sessions. The model alone omitted the individual headline, valuation gap and mixed comparison.
- **AAPL filing.** Four exact passages matched canonical chunks from the Nov 3 FY2026 10-K. They address supplier concentration, shortages, pricing constraints, IT disruption and industrial accidents. They remain lengthy, overlapping and include incidental material on contingencies. These are attributed disclosures. Exact matching alone cannot verify a claim about future events.

### Live transport and cache

- Started from checksum-verified `market-groq-verified.dump` on the WSL peer socket at port 55491. Original `market_pilot_20261218_recovery` remained read-only. New `market_groq_followup_20261228` used `research_groq_followup`, new execution IDs, `gp2` physical/logical counters and `g2` usage periods with baseline-aware checks. Original gp1 13/13, token total 28,435 and all other restored balances unchanged.
- `scripts.groq_followup` passed production compact prompts unchanged through the guarded SDK. The first mock stopped before dispatch on the SDK serialization of zero temperature as 1e-8. Two fresh offline mock runs then matched all 13 prompt signatures, including the scoped specialist evidence. These simulations used separate databases and sent no HTTP. Across the six live reports, all 602 earlier evidence records matched exactly. The newer fiscal tools additionally exposed 14 capex and operating cash flow records from the same underlying sources.
- Dec 29 06:21:30–06:26:35 UTC. Exactly 13 logical reservations and 13 physical POSTs to Groq. All HTTP 200, all `openai/gpt-oss-120b`, all finish reason stop. Zero retries, repairs, other providers or truncations. Input 28,608 and completion 8,943, peak completion 1,151 of 2,000. The matched baseline used 18,178 input and 8,566 completion tokens. The extra 10,807 tokens came mostly from the comprehensive case. The private audit records timestamps, per-call counts, latency, remaining token headers and per-workflow fingerprints.
- **Actual filing cache hit.** The previous blocked repeat missed. This run made one identical request under a fresh execution ID after successful filing completion with external transport blocked. It returned completed with cache_hit true, same model, corpus `a78184f610a9659fb370805a3590089e5e494ef41170009f0e107341a18aaed9`, cache key `e508002a8d204854aa33f7b42b903d8693044478e728305ab840717b34130594`, evidence digest `29683f066931872f9dcb8c91b07d816e3efc55957e051b3dc9fbe6e41dc5d503` and identical request, snapshot, tool results, evidence, analysts, four findings and report. Zero new model reservations or HTTP attempts and no ledger change. This verifies immediate reuse within TTL only.

### Regression, backups and continuation

- 148 focused tests passed, then **616 passed** on separate `market_filing_tests` in 90.54 seconds with one upstream warning, zero failures or skips. Includes all 613 baseline tests and three new guard/accounting tests. All eight Chromium harnesses, fictional public isolation, private checkpoint SSE recovery and mobile checks passed. Backtest byte-identical. No UI, financial formula, portfolio permission or evidence predicate changes.
- Temporary read-only stored dashboard on loopback port 18095 stopped after replay. Chromium matched all six saved report payloads, 31 model citation targets, application details and mixed evidence links, both visible MSFT margins and source labels. Zero external attempts or JS errors. Original and follow-up sources match after replay, including 2,505 prices, 10,102 observations, 210 structured filings, six documents, 106 sections, 930 chunks and vectors, 27 news observations and classifications and empty portfolios.
- In Ubuntu WSL, `$ROOT` is `$HOME/.local/share/market-observatory/pilot-20261218`. Private `groq-v2.json`, `groq-v2.<case>.json`, `groq-v2.repeat.json` and `market-groq-followup.dump` are covered by `SHA256SUMS-GROQ-FOLLOWUP`. Dump SHA-256 `ffa032cb6843771a1e2523a69790b0ec4ac5e74117369ba770c90c259935c36c`. All ten older backup hashes also passed. Fresh `market_groq_followup_restore` matched source, ledger, caches and both checkpoint schemas (100 new, 119 previous checkpoints). All seven new restored executions reproduced their saved JSON offline. Respect normal checkpoint expiry. Use archived JSON thereafter.
- For read-only verification from the repository root, use the following WSL commands. This checks saved reports without new research, migrations or model calls.

```bash
set -eu
source "$HOME/.local/share/market-observatory/pilot-20261218/stored.sh"
(cd "$ROOT" && sha256sum -c SHA256SUMS-GROQ-FOLLOWUP)
export PATH="$ROOT/filing-venv/bin:$PATH" PYTHONPATH="$ROOT/ready-offline:$PWD"
export GROQ_MODEL=openai/gpt-oss-120b DATA_MODE=stored RESEARCH_LLM_ENABLED=false HF_HUB_OFFLINE=1
export PGDATABASE=market_groq_followup_20261228
export DATABASE_URL="${PILOT_DATABASE_URL/market_pilot_20261218_recovery/$PGDATABASE}"
test "$DATABASE_URL" != "$PILOT_DATABASE_URL"
test "$(psql -XAtc 'show transaction_read_only')" = on
python "$ROOT/verify-groq-followup.py"
```

The [cached interest decision](#cached-interest-backfill-completed) has since closed. See the [separate approval scopes](live-provider-validation.md#after-targeted-groq-verification). Docker runtime inventory previously timed out. Private database state, mounts, versions and n8n credentials remain unknown.

## December 28 offline private readiness

No provider authorizations remain. Use only stored artifacts and isolated test databases. The prior live checkpoint retention has elapsed. Read the private JSON for historical evaluation. Keep the live API, jobs and mail off.

### 1. Research quality

Revalidated all seven archived JSON reports in read-only mode and checked all ten dump checksums. Only rejection categories survived (six predicate mismatches, one unsupported sentiment, plus a separate length failure). Raw causes cannot be inferred. Added bounded question ranking, per-item valid interpretations, strict complete JSON parsing, scoped IDs and independent server-validated details. Offline evaluation added RSI, both MSFT margins, the DCF gap, two eligible MSFT headlines and one AAPL headline. Fiscal growth vs relative return is mixed evidence. Only contradictory like-period facts are flagged as conflicts. 103 focused tests passed before final ranking refinements. No model requests or live cache experiment.

### 2. Last-known financial information

111 focused checks passed. Overview and Fundamental now separate display-only retrieval-date reconstructions, current eligibility and NASDAQ session state. Original 24h TTL retained. Explicit cutoffs omit the archive entirely. Initial stored checks gave AAPL $337.76, MSFT $452.15 and NVDA $141.22 with no current market capitalization. Earnings bases are labeled independently. Tests cover the spring DST change, weekends, Thanksgiving, early close and an intraday observation missing that close.

### 3. Fiscal reconstruction

160 focused tests passed. Reconciled unamended 10-Q and 10-K series require compatible fiscal start, taxonomy, tag, unit, accepted chronology, period lengths, an independent matching comparative and no incompatible versions. Preserve both subtraction inputs and reconciliation IDs. Four contiguous quarters only. Cash flow and capex now explicit. EPS is unavailable for rolled quarters. Independent FY minus prior YTD plus new YTD confirmed MSFT Sep 30 2026 revenue $346.445B, net $142.631B, operating income $163.191B, OCF $195.878B, capex $135.921B and FCF $59.957B. NVDA Oct 25 2026 OCF $158.863B matched. Standalone NVDA revenue, net and operating income sums each differed from cumulative by $1M. Withhold newer TTM values and related multiples pending reconciliation. AAPL FY Sep 26 remains the latest full year. Archived multiples use the original fiscal-year basis only. No pilot writes.

### 4. Interest rehearsal

Restored market-groq-verified.dump into market_ready_interest_20261228. scripts/rehearse_interest.py refuses any other database. Original 10,102 row digests identical. 62 inserts and zero on replay. MSFT 28 (14 quarter, 8 YTD, 6 FY), NVDA 34 (16 quarter, 12 YTD, 6 FY). Only positive USD us-gaap InterestExpenseNonoperating, validated acceptance and availability. Exact rows in $ROOT/interest-20261228.private.json. Sorted ID digest a36cf9bd2400e265133514c2b2bf8e349f6c4c40c18a65c22c02d2ba3f1777d2. Independent FY operating income divided by same-accession interest agreed for MSFT 155237/3051 = 50.8807 and NVDA 130387/259 = 503.4247. AAPL commercial paper and current long-term debt do not establish full DebtCurrent. MSFT latest commercial paper precedes the current period. NVDA PP&E-only purchases end July 2020. Broader productive asset payments excluded. No persistent changes.

### 5. NVDA warning

56 risk and routing checks passed. Stored 60-session figures remain 89.1974% volatility and 3.1056 beta. Diagnostic only, omitting just the Nov 23 return pair yields 59.4779% and 2.2206 over 59 pairs. No row edits. See the separate two-date Tiingo approval proposal. An alternative is a user-supplied independent broker CSV with both session closes, currency, volumes, adjustment convention, and corporate action data for offline comparison. Its availability is unverified.

### 6. Refresh preparation

scripts.refresh_plan is a preview only. No registration, timer or provider invocation. 53 scheduling, mocked ingestion, market and news guard checks passed. Calendar offsets, cache hits, budgets, completed reservations and ambiguous slots are exercised. Existing ordinary ingestion still needs physical metering before unattended use.

### 7. Upgrade preparation

Synthetic PG17.10 / vector 0.8.2 setup, upgrade, repeat setup and fresh restore passed. Restored identity and corpus matched, cosine distance zero. The rehearsal now honors local socket host/port. No private source data used. Compose validated against .env.example. Actual private schema and credential state remain unverified.

### 8. Inactive n8n rehearsal

110 mail, access, private API, public isolation and everyday tests passed. The workflow now requests eligibility without triggering a live summary, and the claim renders stored deterministic data. Set the same single ALERT_EMAIL for API and n8n at approved cutover. Local/demo test credentials only. Redirects disabled, Gmail retry off, acknowledgment-only retry retained. No import, credential access, OAuth export, activation or delivery. Runtime n8n validation pending.

### 9. Regression and release gates

Final Python suite 613 passed, no skips or failures, one upstream warning in 118.06s on market_filing_tests. The earlier 591 remain included. Focused counts above overlap. All eight application browser harnesses, public fictional isolation, private checkpoint SSE recovery and stored desktop/mobile screenshots passed. Manual inspection caught a comparison where the current margin was hidden inside the specialist panel. The compact view now shows both 36.15% and 40.31% with independent citations. The stored browser harness verified it with no model or news calls. Lock checks covered 105 pinned and hashed entries. pip check passed. Existing backtest output byte-identical. Read-only count recheck 2,505 / 10,102 / 210 / 6 / 106 / 930 / 930 / 27 / 27, 119 checkpoints and original 13/13 call ledger. Original Groq IDs remain past normal retention. Do not bypass expiration. No hosted CI, private migration or online vulnerability scan.

A second disposable synthetic test upgraded a restored v2 watchlist to v4, initialized checkpoint v2 twice, dumped and restored v4, then separately restored the v2 backup to a clean rollback database. All four identities matched. No personal records used. PG17 checksums for this additional test are in $ROOT/ready_2a4613d26e_*.sha256. The actual stock-review Docker daemon inventory timed out. Verify runtime mounts, owners and extension compatibility privately before any cutover. See [the operator checklist](operations.md#private-inventory-and-cutover-gates).

### Resume from the offline build

Use [the stored dashboard](http://127.0.0.1:18094/dashboard). The previous port 18093 process predates this work. Do not use it to assess the new server logic. For restart from the Windows repository root in Ubuntu WSL, only if 18094 is stopped, run

```bash
source "$HOME/.local/share/market-observatory/pilot-20261218/groq-stored.sh"
export PYTHONPATH="$ROOT/ready-offline:$PWD" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
python "$ROOT/ready-dashboard.py"
```

This persistent helper binds 127.0.0.1 only, verifies the original recovery database and read-only option, and denies outbound connections. The private key instructions under Groq verification still apply. Some existing generic demo labels are used for offline mode. Stored mode on this port uses the real historical pilot. For another browser check, source the same helper in a second repository shell, set NODE_PATH=/tmp/market-browser/node_modules and PLAYWRIGHT_BROWSERS_PATH=$HOME/.cache/ms-playwright, use Node 20 and run `node scripts/check_stored_dashboard.cjs` only against that verified helper. Private images live in docs/review-packets/everyday-private and are ignored by Git and Docker. No external authorizations remain. Review [the separate decisions](live-provider-validation.md#december-28-separate-decisions--nothing-authorized) before any next stage.

Suggested commit — `Improve stored research coverage, dated valuations, reconciled quarters and private operating safeguards`.

## Groq verification

**December 19 Pacific, December 20 UTC. Authorization spent.** All seven workflows ran on the existing isolated recovery database. Two completed with validated model findings, four were partial with validated model contributions and one used only deterministic fallback. Do not rerun the CLI, restore allowances, repeat the cache experiment or start the live API. The next work is the [private readiness plan](#private-readiness-plan--pending-separate-scope).

### Evidence and quality

The supervisor selected domains from natural-language questions with no forced domain list. All runs used an explicit company, annual periods, the same historical cutoff of 2026-12-19 16:24 UTC after classification, and stored revisions through the December 18 close. Historical requests exclude all three current-only valuation snapshots even before TTL expiry. No refresh or TTM substitution. Financial values came from the existing deterministic tools. The configured and returned identity was `openai/gpt-oss-120b` in all 13 responses.

| Question and routed agent | Scoped tools | Calls / cap | Tokens | HTTP seconds | Accepted / rejected model findings | Result |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| AAPL technical | technical_summary | 1 / 1 | 2,766 | 1.389 | 2 / 2 | Partial. Mixed pivot structure and 8.727% above SMA200. No validated RSI interpretation. |
| MSFT financial health, Fundamental | fundamental_summary, fundamental_history | 1 / 1 | 3,799 | 2.695 | 2 / 2 | Partial. Growth and free cash flow supported. Selection omitted the requested margin comparison. |
| NVDA teaching DCF, Fundamental | fundamental_summary, valuation_dcf | 2 / 2 | 2,200 | 1.359 | 1 / 1 | Partial. Conditional $95 per share retained. Reference difference verified separately. |
| AAPL disclosures, Fundamental | fundamental_summary, filing_search | 2 / 2 | 5,399 | 2.519 | 3 / 0 | Completed. Supplier concentration, pricing exposure and supply-chain dependence on IT. Exact passages are long and two overlap in topic. |
| MSFT news, News | news_sentiment, financial_news | 1 / 2 | 4,999 | 3.816 | 0 / incomplete | Fallback only. Eight deterministic coverage, event and tone observations. No accepted model news summary. |
| NVDA vs SPY, Risk | risk_metrics | 1 / 1 | 1,691 | 0.733 | 4 / 0 | Completed. Relative performance and risk figures supported. Standalone SPY volatility and drawdown calculated separately. |
| AAPL comprehensive, Technical → Fundamental → Risk → News | technical_summary, fundamental_summary, filing_search, risk_metrics, news_sentiment, financial_news | 5 / 5 | 7,581 | 4.865 | 13 / 2 | Partial. All four agents and validated synthesis. Tone selected, no individual headline selected. |

- 13 logical reservations, 13 physical POSTs, 13 HTTP 200 responses, no redirects, retries, probes, model switches or other provider requests. 19,533 input and 8,902 completion tokens, **28,435 total**. Transport time totaled 17.376 s, ranging from 0.466 to 3.816 s. Report execution times in table order were 2.30, 3.62, 2.21, 2.82 (resumed segment), 4.06, 1.14 and 67.95 seconds. These exclude inter-workflow waits. The last includes deliberate pacing.
- Of 32 assessable selections, 25 survived. Six failed evidence predicates and one failed sentiment validation. The service retained rejection categories, not raw rejected text or private reasoning. Three single-call tasks used deterministic ordering of accepted model findings. The DCF, filing and comprehensive cases used a validated organizing call. No free-form model prices, forecasts, trades or scores. Truncated news output was discarded whole. The original SDK warning says APIConnectionError because the guard rejected the incomplete payload. The HTTP response actually reported finish reason length at 2,000 completion tokens.
- The first invocation stopped at news. Its remaining slot was retired. The second verified the exact seven charged attempts, response identity, five finished reports and used repeat, then ran only the untouched risk and comprehensive cases with more compact evidence. No ambiguous replay. The truncated response bypassed SDK accounting. Reconciled the known 4,999 once against both exact pilot token counters. Daily and monthly model ledgers now each show 13 calls and 28,435 tokens. The immutable news checkpoint still shows zero SDK tokens. The guard now charges known incomplete usage before rejection.
- Older saved analyst status may read fallback for a partial model contribution. Check finding origin and rejections. New executions distinguish mixed selections and empty output. Replay displays the original question, clears preceding event history and shows partial model contribution accurately. The preserved redesigned UI keeps evidence and diagnostics expandable.

### Independent checks and sources

- Recomputed Wilder RSI14 at 45.3614 and the 200-session price distance from AAPL stored closes (evidence `ev_a2d75b91db6562437f9114bd`). Mixed pivots and price above a long average can coexist. These dates describe historical sessions only.
- [MSFT FY2026 filing index](https://www.sec.gov/Archives/edgar/data/789019/000119312526323660/0001193125-26-323660-index.html) from stored source metadata. Sales of $331.839B vs $281.724B give 17.7887% growth. $133.749B net income gives 40.3054% margin vs 36.1460% in FY2025. Operating cash flow $182.935B less $115.948B capex gives $66.987B. These are fiscal years ended June 30.
- NVDA example only, without real earnings or current pricing. Five flat years of $100 FCFF and zero terminal growth at 10% WACC imply a $1,000 perpetuity value. Add $20 cash, subtract $70 debt and divide by ten shares. $95 is 5% below the assumed $100 reference. All inputs are hypothetical.
- [AAPL FY2026 10-K](https://www.sec.gov/Archives/edgar/data/320193/000032019326000026/aapl-20260926.htm), accession 0000320193-26-000026, filed Nov 3. Items 1A and 8 include “certain components from single or limited sources”. All three quotations matched the corresponding original chunks in the pinned corpus. This verifies attribution and text, not independent truth. No source URL was opened.
- MSFT stored classifications at cutoff were 3 positive, 4 neutral and 4 negative across 11 excerpts. AAPL had 5 positive and 4 neutral across 9. The Dec 19 AAPL signed index was 5/9. Tone describes excerpts and has no price implication.
- Independently calculated sample volatility annualized over 60 returns and beta from aligned covariance and SPY variance. NVDA 89.1974%, beta 3.1056 (`ev_08a4f3ecc3ca2ecb1b245846`), SPY volatility 22.4651%. Over 21 sessions NVDA drawdown was −27.7673% vs SPY −6.8468%, relative return −6.0672 percentage points. **The Nov 23 NVDA observation remains independently unverified** and influences the window.
- Comprehensive AAPL retained 2 technical, 4 fundamental, 4 risk and 3 tone findings. Checked all section IDs and dates against the shared evidence. FY ended Sep 26 revenue $478.834B vs $416.161B, growth 15.06%, net margin 27.60%, current ratio 1.023. Historical market cap was unavailable. Volatility 22.6602%, beta 0.5116, drawdown −8.9167%, relative return −3.7831 points. Growth and above-average price coexist with mixed pivots and recent relative weakness. Synthesis preserved these observations but its explicit conflict list was empty. No current valuation or forecast inferred.

### Recovery, regression and restart

- Verified the original stored counts, credential presence and model, then restored the checksummed pre-run dump to market_groq_dryrun. Offline mock runs included the full seven-route sequence with 14 simulated POSTs, a successful technical cache hit, pinned interruption, completed replay and a separate rehearsal of only the final two routes. An early endpoint check caught SDK path duplication without dispatch. The supervisor now recognizes SEC and monitored uppercase company names. Evidence compaction retains period comparisons, filings, DCF assumptions and sentiment labels. Stored news plus sentiment can use both local tools. Stored-mode model access requires the bounded CLI context. Ordinary navigation cannot install it.
- Live filing execution interrupted after cache lookup and recovered on a fresh connection pool, same cutoff and corpus. All seven completed checkpoint replays were identical. The one permitted transport-blocked repeat **missed**, with no model or HTTP attempts. Direct inspection confirmed the original cached model report existed. The two gathered inputs differed only in filing diagnostics elapsed_ms and embedding_ms. The fix excludes only those volatile measurements from diagnostics in the key. Captured inputs now hash identically and an isolated in-memory cache returned the exact original report. Changed text, strategy and corpus still invalidate the key. No second pilot repeat was made. Live cache reuse therefore remains unproven.
- Initial preflight passed 108 focused cases after correcting four incomplete mock bodies and narrowing the synthesis cap check. Final focused run 112 passed in 32.70s. Full pytest 591 passed in 96.35s, 0 failures or skips, one upstream warning, including the original 576. Counts overlap. Separate market_filing_tests with pgvector 0.8.2. Research, filing, sentiment, valuation and public Chromium harnesses passed. Backtest byte-identical to backtest-filing.json (123 sessions, 85 trades). No hosted CI run.
- Private stored dashboard verified natural-language entry with provider-free SSE progress and seven completed checkpoint loads through the actual SSE route. All 33 displayed findings (25 model selections and 8 fallback) linked to their exact cards. Checked overview and detailed modes, direct answers, takeaways where available, domain panels, gaps, diagnostics and matching JSON. Zero page errors and zero external browser or server attempts. Provider progress was captured during the CLI run. The browser loaded saved outputs without live generation.
- SHA-256 pre-groq.dump `773f9288fcd88e3b353cbd3e39720d3ec9b4238e945566714772ff34cb116dd8`, market-groq-verified.dump `414234a34fff6cfa672ba8b5474e40dca5a2bf1209ecab681f1ebea5b47cd0fe`. All ten checksums passed including eight originals. A fresh market_groq_post_restore matched the pilot counts, cache and embedding digests, usage ledger, 119 checkpoints over eight threads, and all seven reports. Independent checks passed on both databases.
- Preserved market_pilot_20261218_recovery on the WSL peer-only socket, port 55491, with 2,505 prices, 10,102 SEC facts, 210 accessions, six primary documents, 106 sections, 930 chunks and embeddings, three valuation profiles and 27 news observations plus 27 classifications. Corpus `a78184f610a9659fb370805a3590089e5e494ef41170009f0e107341a18aaed9`. The pilot-only checkpoint schema is research_groq_pilot. Keep the original pilot name, private database, environment and volumes untouched.

Reuse [the local dashboard](http://127.0.0.1:18093/dashboard) if running. When stopped, in Ubuntu WSL as nthuang from the repository root run

```bash
source "$HOME/.local/share/market-observatory/pilot-20261218/groq-stored.sh"
python "$ROOT/local-dashboard.py"
```

This starts the existing cluster if necessary, verifies identity and read-only mode, enables local completed replay only and blocks external connections. Do not initialize any database. In a second Ubuntu shell list the private execution IDs and copy the local research key without printing it.

```bash
ROOT="$HOME/.local/share/market-observatory/pilot-20261218"
python3 -c 'import json,sys; print(*[(w["name"],w["id"]) for w in json.load(open(sys.argv[1]))["workflows"]],sep="\n")' "$ROOT/groq-v1-continuation.json"
clip.exe < "$ROOT/research-key.private"
```

Paste into Settings → Private access → Private research key, clear the clipboard, then open Research → diagnostics → Recover a private saved execution. Enter an ID, check the execution and load the saved report. Normal checkpoint retention is seven days from execution, independent of the five-minute report cache. After expiry inspect the private JSON artifacts without bypassing retention. The first five reports use groq-v1.NAME.json and the last two groq-v1-continuation.NAME.json. The continuation audit includes all 13 HTTP records. Keep these files private. For offline evidence verification in another repository shell source groq-stored.sh and run `python "$ROOT/verify-groq.py"`. Recheck the private dumps with `(cd "$ROOT" && for f in SHA256SUMS*; do sha256sum -c "$f"; done)`.

Suggested commit message: `Verify bounded Groq research on stored evidence and fix filing cache identity and replay reporting`.

### Private readiness plan — pending separate scope

1. Review the rejected-output and length-limit cases offline using synthetic responses. Keep strict predicates, preserve exact quotations and validate mixed-origin presentation. Require separate approval for any new Groq run or cache repeat. Check the fixed filing key in a future authorized live pilot.
2. Present expired quotes only in a clearly dated last-known section with provider, currency, price time, share basis, retrieval and expiry. Exclude expired values from current metrics, screens and historical calculations. Separate TTL from the latest fully closed exchange session. Test holidays, weekends, early closes, DST and missing closes.
3. Reconstruct newer TTM earnings only from four compatible contiguous fiscal quarters with matching units, basis and cutoff eligibility. Verify any inferred Q4 against the annual and nine-month facts, revisions and accession lineage. Keep annual earnings labeled by fiscal year when reconciliation fails.
4. On a fresh restore, dry-run the cached SEC interest-expense backfill. Compare IDs, exact tags, sign, context, units, accession, acceptance time and industry exclusions. Require a narrowly reviewed diff, backup, idempotent second pass and coverage-ratio replay before any approved persistent operation. No SEC requests needed. Verify complete debt components and PP&E cash purchases separately. Leave debt and capex unavailable when components are incomplete.
5. Independently verify NVDA Nov 20 and 23 with the proposed two-date Tiingo comparison only after approval. Compare raw and adjusted OHLCV, corporate actions and session timing. Preserve the original observation and warn on affected metrics until resolved.
6. Stage schedules disabled. Rehearse incremental jobs with calendar gates, per-provider daily and monthly reservations, physical dispatch caps, single flight, failure stops, stale-data warnings and no automatic replay of ambiguous attempts. Require individual provider and scheduler approval.
7. Before any private stock-review upgrade, inventory versions, ownership, schemas, portfolios, volumes and active automation. Back up privately, checksum and restore separately. Rehearse the exact migration and rollback there, compare counts, financial provenance, portfolio isolation and backtest output, and seek explicit approval for a maintenance window. Keep the original volume.
8. Finally, inspect an inactive n8n import, credential binding, allowlisted destinations, private headers, recipient, duplicate suppression, leases and acknowledgment handling. Only after separate Gmail approval send one manual test and verify delivery and no duplicate. Keep scheduling disabled until signed off.

## Earlier continuation: hosted CI durable-news failure — December 11, 2026

The reported hosted run had 525 passes and one DID NOT RAISE Crash
failure in test_news_crash_after_physical_request_not_repeated; embedding acceptance
passed. This cycle fixes a confirmed local-lock collision, not provider behavior.
No live-provider verification, private .env/DB changes, commits, pushes or deployment.

### Confirmed root cause and deterministic reproduction

news_cache.exclusive used 64 process-local Lock stripes for every resource name.
The financial_news tool first holds exclusive('news-budget'), whose legacy stripe
is 29. Before invoking Tavily, its provider guard reserves the physical attempt
through ExecutionJournal.reserve and exclusive('graph-usage:'+thread_id). A random
UUID can map that DIFFERENT resource to stripe 29 too (roughly 1/64 under uniform
hashing). The nested nonblocking acquire then fails locally. No competing query
or PostgreSQL advisory lock is needed to trigger this false contention.

ExecutionJournal raises BudgetExceeded('Execution ledger busy'); ToolRegistry
correctly converts that into a limited tool result. The graph returns normally.
The mocked Tavily search was NEVER reached, so its Crash(BaseException) did not
exist to propagate. The test's pytest.raises(Crash) consequently failed. LangGraph
was not swallowing the simulated Crash.

Forced-collision reproduction on exact hosted Python 3.13.18, BEFORE the fix:

```json
{"route":"workflow","companies":["AAPL"],"domains":["news"],
 "tools":[{"name":"financial_news","status":"limited","message":"Execution ledger busy"}],
 "physical_calls":0,"provider_availability":null,"legacy_stripe":29,
 "journal_usage":{"steps":1,"tool_calls":1,"llm_calls":0,"news_calls":0,"tokens":0,"per_domain":{"news":1}},
 "reserved_slots":[]}
```

The forced run reproduced the exact DID NOT RAISE failure (1 failed, 12.44s).
The original hosted log did not record its UUID; the supplied GitHub job page was
not readable through the available web tool. Do not claim that the hosted UUID
itself was retrieved. The confirmed reproduction demonstrates the code defect and
why random local passes did not establish reliability.

Reviewed and ruled out for the reproduced case: correct company/news routing;
DATA_MODE=live and configured dummy keys (availability null); original 2026-01-03
UTC cutoff selects the valid 2026-01-02 closed session; fresh per-test app/checkpoint
schemas and empty response cache; no exhausted journal/news-call quota; default
90s live-research deadline. The outer news budget commits before entering the
provider guard, which is exactly where the nested collision occurred. Conftest
continues blocking all unmocked SDK calls. Test-order/clock/OS changes are not
required: the collision reproduces alone on the hosted Python version with the
same base locks. Public-demo changes did not prevent this route.

### Fix and regression coverage

Modified files:

- backend/news_cache.py: replace modulo-striped local locks with guarded exact
  active-key reservations. Same-key concurrent/reentrant access remains nonblocking
  busy; distinct keys can nest. PostgreSQL session advisory keys/acquire/unlock,
  provider quotas, committed attempt slots and recovery policy are unchanged.
  Entries are removed on exit, including BaseException; idle UUIDs do not accumulate.
- tests/test_database_integration.py: preserve pytest.raises and original random
  case; add deterministic legacy-stripe collision case. Assert one physical call,
  committed news:AAPL:tavily slot and news_calls=1 before recovery; assert resume
  and completed replay never repeat that call. Unexpected normal completion prints
  only sanitized route/tool/physical-call/budget diagnostics.
- tests/test_news_cache.py: verify distinct old-stripe-colliding keys can nest,
  exact duplicate resource is still busy, and both keys release after BaseException.
- docs/research-development-handoff.md: this record. No workflow/dependency change
  was needed or made. Temporary diagnostic hook script was removed.

### Actual verification

Pre-fix, original Python 3.13.5 + optional local profile:
individual failing test 1 passed / 7.70s; integration file 30 passed / 18.33s;
unchanged full suite 526 passed / 122.15s. These successful random runs did NOT
invalidate the subsequent deterministic failure.

Provisioned separate /tmp/market-ci-31318 using uv with Python 3.13.18 and exact
hash-locked requirements-bootstrap.lock + requirements.lock ONLY (85 packages),
matching the hosted test job rather than installing optional inference packages.
This is Linux/WSL, not a claim of identical GitHub runner hardware/OS image.
PostgreSQL 17.10 with pgvector0.8.2, random disposable schemas/databases only.

Post-fix on Python 3.13.18:
- Focused crash cases + news-cache tests: 22 passed / 11.84s.
- Complete database integration file: 31 passed / 15.36s.
- Complete suite: **528 passed, zero failed/skipped, 95.08s**, one upstream
  Starlette/AnyIO deprecation warning.
- Repeated focused verification: **20 independent executions, 40 case passes,
  zero failures**, each with random AND forced-collision IDs. The loop stopped on
  any failure and used no retries. A separate newly created disposable database
  prevented cross-process advisory-lock contention with the full-suite database.
- Actual private Chromium checkpoint lookup/interruption/SSE recovery/completed
  replay passed under Python 3.13.18, with providers disabled.
- pip check and compileall passed. Downstream backtest and portfolio artifact
  comparisons were byte-identical; repeated screening output was byte-identical;
  news policy 60/60 retrieval and 16/16 guardrails passed.
- Matching native-client equivalent of CI's complete filing DB restore step passed
  fresh/upgrade/repeat/custom dump restore, preserved corpus/identity/vector snapshot.

The supplied workflow and downstream scripts were reviewed: service-container
pg_dump/restore credentials/localhost:5432 match its internal service port, public
browser rate windows remain preserved, locks/model/retrieval/human gates remain.
No additional compatibility defect was confirmed. Docker-based downstream jobs
and actual hosted runner behavior must still be observed in the NEW hosted run;
local native equivalents do not establish hosted success. Embedding acceptance
already passed in the reported hosted run; it was not unnecessarily rerun here.
The owned native test cluster was stopped after verification; files were preserved.
Reproduction environments remain under /tmp when retained by WSL; restart only
that owned cluster before reuse, and restore ephemeral resources only if absent.

### Exact continuation and hosted requirement

Review/stage only these four files, then commit/push only by operator choice.
Suggested message: `fix: avoid striped-lock collisions in durable news reservations`.
A rerun of the old failing SHA does not include this fix. Inspect the new SHA's
unit/integration result AND every downstream Docker/browser/artifact/security job
and embedding-acceptance job before marking hosted CI accepted. Do not claim
hosted CI passes until that run actually succeeds. Live providers remain paused.

Reproduce locally from repo with PYTHON_DOTENV_DISABLED=1 and an explicitly
selected disposable TEST_DATABASE_URL (never the private/live DSN):

```bash
/tmp/market-ci-31318/bin/python -m pytest tests/test_database_integration.py::test_news_crash_after_physical_request_not_repeated -q
/tmp/market-ci-31318/bin/python -m pytest tests/test_database_integration.py -q
/tmp/market-ci-31318/bin/python -m pytest -q
NODE_PATH=/tmp/market-sentiment-browser/node_modules /tmp/market-ci-31318/bin/python -m scripts.check_research_resume
```

The prior feature/release records below are historical and do not claim that the
reported hosted failure was previously accepted.

## Latest cycle: fictional public demo and Docker acceptance — December 11, 2026

Resume here. Final full regression **526 passed, zero failures/skips, 94.06s**,
one upstream Starlette/AnyIO deprecation. The 520 baseline is preserved with six
new scope, seed, independent-data, approval and benchmark-parity cases. Initial
Git status was clean; no commits/pushes/deployment/live providers/private .env or
private DB actions were performed. Four agents and financial formulas preserved.

Checkpoint 1 complete: public_demo.py generates 625 independent sessions each for
DEMO/DEMOL/EDUCO + DEMO_BENCH/EDU_BENCH. Public ingestion branches before historical
CSV reads; original market fixtures/backtest remain unchanged. Seed refuses
nonempty/unmarked DBs. Startup verifies marker, exact symbols/OHLCV/history,
synthetic financial data and absence of private portfolios. Three fictional
statement identities reuse/scaled original fictional fixture; DEMO filing/news/
sentiment/portfolio adapters remain. Public benchmark closes are shared by market,
technical and portfolio paths. Fixed duplicate DEMO choices, a long benchmark
select mobile overflow and a lingering real-ticker target-allocation example.
Actual native public harness passed, zero external browser requests. New public
screenshots captured only after acceptance and visually inspected.

Checkpoint 2: Docker Desktop 4.44.3 / Engine 28.3.2 now available. NEW isolated
market-fictional-20261211 project: base/public image build, explicit migrate/ingest,
verified fictional initialization, health/smoke, public browser across all eight
workspaces, explicit checkpoint revision 2, restart and post-restart smoke passed.
No stock-review/n8n volume was reused. Optional CPU image built; 26 focused tests
passed with --network none. Explicitly copied existing pinned model assets into
separate network-disabled container: real BGE and sentiment integrity passed.
New market-vector-20261211 PG17.10/pgvector0.8.2 infrastructure passed full synthetic
fresh/upgrade/repeat/dump/restore, source/hash/identity/vector preservation.
Measurements: initial cached rebuild + dependency initialization to healthy 37.60s;
final public image 160425351 bytes, optional 201641395; idle API 141.1MiB/.20% CPU,
Postgres 70.32MiB/.00%; 30 loopback health calls median10.71/p9525.21ms, zero errors.
These are single-host idle/sequential observations, not scalability/peak guarantees.

Checkpoint 3 complete for representative synthetic rehearsal only. The actual
private backup was neither supplied nor used; actual private upgrade remains a
separately approved operator action. Existing operations.md commands retained.

Checkpoint 4 measured: 30 warm samples per actual PostgreSQL/API/storage workload,
including real PostgreSQL portfolio service 34.29/53.00ms median/p95. Distinguish
that from the standalone public portfolio example's separate SQLite DB. Cache
hit/miss is the actual PostgreSQL storage boundary; successful model-backed full
report cache remains approval-dependent/offline-disabled. Thirty real retrieval
queries each on the frozen six-document fixture: keyword38.35/66.62ms,
semantic43.93/56.69ms, hybrid46.75/115.41ms. Local sentiment median3.78ms first run.
Retained both PG benchmark artifacts and prior SQLite measurements unchanged.

Checkpoint 5 prepared: approved_pilot.py supports separately acknowledged market,
facts, filings, Groq, Tavily-only and RSS-only stages. Guards reject non-PostgreSQL,
non-market_pilot_* DBs, missing marker, wrong membership or any portfolio rows.
Only OFFLINE init ran: owned market_pilot_20261211_ready database, application
schema + AAPL/MSFT/NVDA membership, NO provider requests. Exact commands/scopes
are in live-provider-validation.md; a CLI flag is not permission. Gmail remains
manual after approval. PORTFOLIO_LLM_ENABLED stays false, no personal portfolio
export. Private environment must never be started live as an unapproved pilot.

Checkpoint 6 prepared: CI adds public fictional seed/content tests and built-demo
browser acceptance; original eight historical regression browser harnesses still
run in separate local mode with all assertions. Locks/native PG/model/financial/
evidence/backtest/news/security checks and separate human release gate retained.
Hosted CI has not run. Exact staging/commit/push/Actions instructions are in
fictional-public-demo.md; no Git mutation was performed.

Checkpoint 7: full526 + legacy eight browsers/private checkpoint/SSE recovery,
real optional Docker models, frozen retrieval integrity (human release false),
news60/60 + guardrails16/16, exact backtest, all-profile audit zero known advisories,
syntax/Compose verification. Evidence is data/processed/fictional_*.json. No human
judgment, frozen evaluation, historical CSV or protected result was overwritten.

Read fictional-public-demo.md, release-readiness.md, deployment.md, operations.md,
live-provider-validation.md and performance-benchmarks.md. Review current diff.
Remaining gates: 287 human filing judgments, 17 sentiment human reviews, separately
approved real-company/provider stages, actual private-backup rehearsal, observed
hosted CI/HTTPS hosting. Local fictional acceptance is not real-issuer accuracy.
Maximum/concurrent load and full live report-cache performance remain unmeasured.
Do not rebuild major features or add an agent/model/framework.
Verification finished with both task-owned Docker projects and the network-disabled
model container stopped, preserving all volumes/files. The owned native cluster
was stopped too; pilot data under /tmp is disposable and may need recreation if
WSL clears it. Existing stock-review/n8n resources were not stopped or modified.

## Latest cycle: release preparation — December 10, 2026

Resume here; the sentiment/portfolio section below is the completed feature
baseline. Current targeted release regression: **520 passed, zero failed/skipped,
84.58s**, one upstream Starlette/AnyIO deprecation. No new agent/model/framework.
Initial Git status was clean; prior feature work was already committed by the user.
This cycle remains uncommitted. No private .env/live DB/provider/email/deployment actions.

Checkpoint status and continuation:

1. Targeted release review complete; fixed unauthenticated live legacy `/ask`,
   `/stock-news`, `/ai-summary/latest` paths. They now share X-Research-Key gating;
   dashboard and inactive n8n callers supply it. Three new rejection tests run
   before refresh; four existing live functional calls now explicitly authenticate.
   Initial regression exposed only those old auth expectations (3 failures, then 1);
   all financial assertions retained. Latest suite 520 passed. Re-audit of all
   dependency profiles: zero known vulnerabilities, not universal security acceptance.
2. Docker environment blocked. Outside sandbox: Ubuntu running, docker-desktop
   stopped, Docker client 28.3.2, Server null, docker_engine pipe missing. No loop,
   builds, image sizes or container resource/startup claims. Four Compose configs
   validated. Native verification continued with existing resources, no rebuild.
3. Existing-DB upgrade procedure prepared in operations.md: read-only preflight,
   private consistent DB/n8n backup, hash/list plus actual restore, separate rehearsal,
   explicit app/checkpoint/optional schema setup and restore/switch rollback. Native
   synthetic PG17.10/pgvector0.8.2 fresh/upgrade/dump-restore passed; the actual
   private stock-review backup was not inspected/restored/upgraded.
4. AAPL/MSFT/NVDA pilot prepared in live-provider-validation.md; all providers
   remain separately approval-pending. No actual disclosures/results invented.
5. Independent review export ready: docs/review-packets/filings.html (287) and
   sentiment.html (17), escaped read-only batches of 20. No judgments approved,
   grades modified or frozen corpus/split changed. Script refuses packet overwrite.
6. Groq representative model-backed validation remains approval-pending.
7. n8n static review complete and summary authorization caller fixed. Workflow
   remains inactive; OAuth/Gmail/schedule runtime and delivery remain pending.
   Documented lease/ack ambiguity: no exactly-once inbox guarantee.
8. Partial measured benchmark completed: release_offline_benchmarks.json records
   environment, first + five warm samples, 868 fixture rows, in-process SQLite
   endpoints, screening 1/3/5, DCF/portfolio/research and process RSS. All research
   cache_hit flags false: true hit/miss profiling, 20-symbol/concurrent load,
   query counts, browser paint/live/Docker timings and optimization remain pending.
9. All eight actual Chromium workspace harnesses passed; no framework rewrite.
   Private checkpoint lookup, interrupted SSE resume, stable ID/completed replay
   passed independently. Auth key label now explains legacy callers too.
10. Public fixture deployment plan prepared, not hosted. Requires dedicated
    fictional DB/network with no private keys, trusted HTTPS proxy and tested restart.
11. Existing CI definition reviewed; covers engineering checks and keeps human
    acceptance separate. Hosted jobs not triggered/observed. Git/Actions commands
    and logical commits are in deployment.md. No commit/push/history rewrite.
12. README architecture diagram, measured benchmark scope, historical screenshot,
    walkthrough and five role-specific resume alternatives prepared. Current isolated desktop/mobile captures are now in docs/dashboard-current.png
    and docs/technical-mobile-current.png, browser-generated and visually inspected.

Actual independent native checks this cycle: both real offline model acceptances,
complete DB dump/restore, eight browsers/private recovery, frozen-v2 retrieval
integrity (zero scope/cutoff/excerpt violations; release_accepted=false), exact
protected backtest reproduction, news policy 60/60 retrieval + 16/16 guardrails,
pip check, inline JS syntax and Compose validation. Retained release audit,
benchmark, native/model and retrieval artifacts under data/processed/release_*.
The old actual sentiment evaluation remains unchanged and independently unreviewed.

Next: read release-readiness.md, operations.md, deployment.md,
live-provider-validation.md and performance-benchmarks.md. Review this diff; finish
missing benchmark workloads and review public fixture content: historical real-ticker
market panels do not yet meet a strictly fictional-only hosting scope. Obtain each provider
approval before live work. User completes judgments; Docker Desktop must become
available for runtime tests. Hosted CI requires an operator-selected commit/push.
Do not treat these dependencies as completed checkpoints or start private live API
for an unapproved pilot (startup can refresh markets). External portfolio LLM stays off.
Use existing /tmp/market-sentiment-* resources only if present; restore only if absent.
Re-run applicable checks for new fixes, not a broad feature rebuild.

## Latest cycle: sentiment and private portfolios — December 10, 2026

**Resume here. All seven implementation checkpoints complete. Final full suite:
517 passed, zero failures or skips, 88.77 seconds; one upstream Starlette/AnyIO
deprecation warning.** This section supersedes earlier cycle progress below.

Implemented immutable news observations (application revision 3), pinned optional
financial DistilRoBERTa ONNX inference/evaluation, strict historical aggregation,
News Agent tools/evidence and responsive sentiment workspace with aligned stored
price context. Implemented private decimal/FIFO portfolio journals (revision 4),
preview/idempotency/authorization, actual-ledger cash-flow-aware performance,
bounded XIRR, risk/allocation, typed private APIs, dedicated dashboard and scoped
read-only Quantitative Agent research. Four specialist agents remain unchanged.

Supported serializer remediation updates LangSmith to 0.16.12, LangGraph SDK to
0.4.16 and PostgreSQL saver to 3.3.0, replacing vulnerable orjson with upstream
meteorjson 3.13.0. Final all-profile audit: zero known vulnerabilities. Separate
checkpoint revision 2 explicitly upgrades the reviewed known old ledger; all ten
upstream saver DDL strings were unchanged. Frozen prior revisions remain intact.

All eight local Chromium workspaces passed. Public sentiment, screening and
portfolio checks passed; private checkpoint/SSE interruption/resume/replay passed.
Native PostgreSQL 17.10/pgvector 0.8.2 fresh/upgrade/dump-restore, real BGE and real
sentiment inference, filing retrieval integrity, unchanged backtest reproduction,
news-policy evaluation, deterministic portfolio artifact, pip/syntax/Compose checks
passed. Final sentiment local/public browsers were rerun after price alignment.
Filing evaluation --check correctly refuses release: human review remains pending.
Docker runtime is unavailable (one current pipe probe); hosted CI did not run.
The owned disposable PostgreSQL cluster was stopped after verification, and the
temporary WSL keepalive ended. No database files were deleted; /tmp persistence
is not guaranteed. Restart that owned cluster if present, otherwise restore once.

Read [the completion record, file inventory and exact verification commands](sentiment-portfolio-verification.md),
[financial sentiment](financial-sentiment.md), [portfolio analytics/API](portfolio-analytics.md)
and [dependency security investigation](dependency-security.md) before continuing.
The record includes per-checkpoint focused results and suggested commit messages.

Remaining release gates: independent review of 287 filing judgments, approved
real-company/live-provider evaluation, Docker builds/runtime smoke tests and
hosted CI. Sentiment challenge labels are independently unreviewed. Classifier
scores are uncalibrated general text tone, not target-company attribution or
returns. Portfolio corporate actions/FX/tax metadata are incomplete; unsupported
flow timing/missing prices withhold analytics. Single-owner private keys are not
multi-tenant isolation. Private portfolio SSE is ephemeral; ordinary research
durable recovery remains. External portfolio LLM export defaults off.

No commits, pushes, deployments, live database migrations, private .env edits,
real email, live provider requests or existing-volume deletions occurred. Review
the uncommitted diff, then complete only the open authorized acceptance gates.
Recreate disposable /tmp resources only if absent; use the current completion
record paths rather than older technical-cycle paths below. Do not restart RAG,
technical, valuation or screening implementation. No additional specialist needed.

## Historical records from preceding implementation cycles
## Latest continuation — December 10 technical analysis and stock screening

**Resume here. Checkpoints 1–7 implemented; final pytest: 476 passed, zero failed
or skipped, one upstream Starlette/AnyIO deprecation warning, 81.88 seconds.**
Preserved the 414-test baseline and added 62 focused cases. Four specialists,
LangGraph/StructuredTools, financial RAG/model/index/review artifacts, existing
financial/valuation formulas and original backtest remain. No commits, pushes,
deployment, live provider requests, private .env changes or live database changes.

### Completed checkpoints and actual evidence

1. Prepared `financial-rag-operator-checklist.md` and bounded AAPL/MSFT/NVDA pilot
   commands. Added causal stochastic K/D, CCI, Williams R, ROC, VPT, ADL, CMF,
   relative volume, volume confirmation, slopes/alignment/consistency, normalized
   ATR/descriptive bounds, Bollinger widths, contraction/expansion, volatility
   regimes and 52-week distances. Existing smoothing/adjustment/gap conventions
   retained. No daily approximation mislabeled intraday VWAP.
2. Confirmed pivots, trend relations/zones, eight chart patterns and five candle
   types, breakouts/breakdowns, gaps/pullbacks/retests. Initial technical group:
   **23 passed in 6.75s**. Observed pivots and confirmable dates are distinct;
   candidates/confirmations/invalidations and actual exchange-close timestamps
   respect cutoffs. Positive and negative fixtures include invalidation and
   insufficient/missing data. No predictive probabilities or price targets.
3. Extended SVG workspace with supported parameters, selectable indicators,
   optional annotations and lifecycle details. Added five scoped Technical tools
   sharing deterministic reports, synthetic provenance and finite evidence
   predicates. Evidence/cache version `technical-structure-evidence-v3`.
   Final focused Technical Agent + existing agent/LangGraph group:
   **49 passed in 10.64s**. New indicator definitions bypass the model.
4. Current watchlist/custom subset/explicit DEMO universe abstraction, bounded
   typed query groups, metric/operator allowlists, sorting, pagination,
   missing-data explanations, per-metric provenance and snapshot fingerprints.
   PostgreSQL read-only transactions/local statement timeouts; cooperative
   deadlines and per-process concurrency slots. No new schema or service.
5. Fundamental valuation/growth/profitability/health, technical and aligned risk
   filters reuse existing calculations. Historical filing availability and
   current-only quote restrictions preserved; nonpositive P/E cannot pass as
   cheap. Screen tests cover missing/undefined ratios, period/currency metadata,
   financial sources, numerical bounds, lazy domains, scope, sort and pagination.
   Combined focused screening/technical group: **54 passed in 24.06s** before the
   final eight agent/education additions; final aggregate above includes all.
6. Stock Screener UI: eleven visible editable presets, grouped filters/AND/OR,
   columns, sort/pages, exclusions, freshness, snapshot inspection and transfers
   to Technical/Fundamental/Valuation/Comparison/Research. `/ask` accepts typed
   request-owned filters; three explicit natural examples are deterministic.
   Ambiguous thresholds require explicit filters. No fifth agent or hidden score.
7. Up to eight historical cutoffs, finite fictional DEMO daily history and
   DEMO_BENCH risk, separate reproducible descriptive artifact and documentation.
   Full regression and actual native/browser/model checks completed as below.

### Final verification and release limits

- Newly initialized disposable **PostgreSQL 17.10 / pgvector 0.8.2**, UTC, port
  55447, database `technical_test`; full pytest **476 passed**, no skips.
  The old /tmp resources were absent. Restored unchanged hash-locked Python and
  pinned native PG using the existing script; no architecture redesign.
- All **six Chromium workspaces** passed: technical, fundamental, valuation/
  comparison, research, filings and new screening. Screening checks actual API
  values/provenance, editable combined filters, historical exclusions, confirmed
  pattern annotations, technical panels, research/fundamental transfer, mobile
  width and zero external browser requests. Final actual public-demo screening
  passed with original rate limits. Native public-demo HTTP smoke also passed.
- Private checkpoint browser: HTTP 200, stable research ID, actual SSE recovery,
  completed replay and mobile passed, using only random disposable schemas.
- Restored unchanged optional embedding lock/pinned BGE assets. Offline inference
  acceptance passed: dimension 384, normalized embeddings, exact excerpts and
  eight real-tokenizer chunk checks. Existing frozen retrieval evaluation ran on
  a new random disposable database: all strategies/splits had ZERO company,
  cutoff and excerpt-integrity violations. `--check` exited 1 as expected:
  **release_accepted FALSE**. Proposed rankings are not human acceptance.
- Independent **287 relevance judgments remain pending**. No real SEC/Groq/
  Yahoo/Tavily pilot, real-company relevance/parse acceptance or hosted CI ran.
  Frozen RAG artifacts/gates remain unchanged. Pilot commands are prepared only.
- Original backtest reproduced byte-for-byte. News-policy evaluation: 60/60
  retrieval cases and 16/16 guardrail expectations, zero unsupported probes
  accepted. This is authored-fixture policy verification, not live accuracy.
- Separate `data/processed/screening_descriptive_demo.json` reproduced byte-for-
  byte from fixed fictional cutoffs. It is descriptive membership, not a strategy
  return study. No original backtest output was replaced.
- Python/JavaScript syntax, pip check and CI YAML parsing passed. All three Compose
  configurations (automation, demo, opt-in RAG) passed config validation using an
  empty temporary Docker client config, with .env.example explicitly selected.
- **Docker runtime remains unverified.** WSL has no Docker integration; Windows
  readiness probe could not find the docker_engine pipe (and reported private
  client-config access denied). No further daemon loops, builds, volume changes
  or container deployment. CI now includes separate deterministic-screen replay
  and public screening browser steps; hosted execution is unobserved.
- **NEW unresolved security finding:** pip-audit 2.10.1 against bootstrap/base/
  optional embedding locks reports FOUR orjson 3.13.0 advisories:
  PYSEC-2026-4403, 4404, 4405, 4406 (CVE-2026-111182, 111186, 111189, 120506).
  No fixed versions are listed by the audit; pip/PyPI checked 3.13.0 as latest.
  No advisories were ignored and locks were not silently downgraded. Retained
  actual report: `data/processed/technical_dependency_audit.json`. Earlier clean
  audit notes below are historical and do not supersede this finding. Resolve
  and re-audit upstream/framework compatibility before release; do not claim
  security acceptance. This is separate from passing tests and pending RAG review.

### Behavior and limitations to preserve

Historical screens use **current membership and revised price history**, not
vintage prices or historical index constituents. Sector/broad-index datasets are
unavailable and rejected. Explicit cutoffs exclude unclosed sessions and future
confirmations, require financial availability and retain endpoint gaps as null.
Current screens reuse the latest stored closed endpoint with explicit stale dates.
No currency conversion, inferred historical current quote, cross-company fiscal
alignment guarantee or automatically chosen DCF assumptions. Unknown fetch
provenance stays unknown. Geometric confirmation is not predictive validity.
DEMO is fictional and finite through June 2026; its risk benchmark is fictional,
never actual SPY/QQQ. At most 20 companies, 20 conditions/columns/rows per page,
four groups and eight replay dates. The service is an on-demand bounded snapshot,
not a persisted point-in-time market database. See methodology docs for formulas.

### Files and continuation

New: `backend/technical_indicators.py`, `market_structure.py`, `technical_demo.py`,
`screening.py`, `screening_api.py`, `screening_routing.py`, `static/screening.js`;
`tests/test_technical_extended.py`, `test_market_structure.py`, `test_screening.py`,
`test_technical_agent_extended.py`; `scripts/check_screening_dashboard.cjs`,
`evaluate_screening.py`; two separately named processed JSON artifacts; operator
checklist and `docs/stock-screening.md`.
Modified: technical/API/schema/routing, Technical Agent registry/policy/evidence,
dashboard, browser orchestrator, exact tool-allowlist test, CI, README and technical/
agent/handoff docs. No dependencies, existing filing services or schema changed.

Exact safe startup/verification commands and example workflows are in
`docs/stock-screening.md`; SEC pilot commands require explicit operator approval
in `docs/financial-rag-operator-checklist.md`. Review this diff, then resolve the
upstream security finding, independent review, approved real-company pilot and
Docker/hosted CI acceptance. Do not restart RAG development or imply missing
sector/index coverage. No next implementation checkpoint is left half-built.

Optional suggested commits (none created):
`feat: expand confirmed technical analysis and agent evidence`;
`feat: add deterministic stock screening and historical research workspace`.

### Verification environment

WSL Python 3.13.5: `/tmp/market-technical-venv/bin/python`; PG clients:
`/tmp/market-technical-pg17/bin`; cluster `/tmp/market-technical-pg17-data`, log
`/tmp/market-technical-pg17.log`; pinned model `/tmp/market-technical-bge`;
Playwright 1.65.1 `/tmp/market-technical-browser/node_modules`, existing home-cache
Chromium; Node20 `/home/nthuang/.nvm/versions/node/v20.20.2/bin/node`.
Always set PYTHON_DOTENV_DISABLED=1 and explicit disposable TEST_DATABASE_URL.
The WSL distro was terminating between commands and clearing /tmp; a temporary
keepalive was used during verification. These /tmp paths are ephemeral: check
them before use and restore only when absent. Existing helper
`scripts/build_disposable_pgvector.sh /tmp/market-technical-pg17` rebuilds pinned
native binaries without system package installation. No existing cluster was
reused or system port 5432 touched. All application/browser helpers cleaned up
their temporary processes and random schemas; process inspection found no API or
browser left running. Disposable PG17 was stopped cleanly after final verification;
temporary verification wrapper scripts were removed. Only repository changes and
separately named review artifacts remain. WSL keepalive is stopped at turn end;
its /tmp resources may disappear with distro shutdown (do not claim retention).

If resources still exist, restart ONLY that disposable cluster before the example
startup/verification commands, from the repository root in WSL:

```bash
export PATH="/tmp/market-technical-venv/bin:/tmp/market-technical-pg17/bin:$PATH"
export PYTHON_DOTENV_DISABLED=1 DATA_MODE=demo
pg_ctl -D /tmp/market-technical-pg17-data -l /tmp/market-technical-pg17.log \
  -o '-h 127.0.0.1 -p 55447 -k /tmp' start
export TEST_DATABASE_URL=postgresql+psycopg2://nthuang@127.0.0.1:55447/technical_test
python -m pytest -q
NODE_PATH=/tmp/market-technical-browser/node_modules python -m scripts.check_application_browsers --harness screening --harness technical
python -m scripts.evaluate_screening --output /tmp/screening-replay.json
cmp data/processed/screening_descriptive_demo.json /tmp/screening-replay.json
```

If /tmp has been cleared, restore the unchanged lock environment and pinned assets,
and initialize a NEW UTC disposable cluster. Keep WSL alive across restore/test
commands. Do not substitute any private/live database to avoid environment setup.

## Earlier checkpoint note — retained as implementation history

Checkpoint 1/2 focused verification: **23 passed in 6.75s** covering preserved
indicators, added stochastic/CCI/Williams/ROC, VPT/ADL/CMF/relative volume, slopes,
alignment, normalized ATR/band widths/causal volatility regimes; delayed pivots,
double tops/bottoms, triangles/rectangles, head/shoulders, invalidation, candles,
breakouts and retests. Future pivots are unavailable before their right-window
confirmation; geometric matches do not imply predictive success. More integration
verification follows. No existing financial formula or original backtest changed.

Operational RAG checklist/pilot prepared in financial-rag-operator-checklist.md;
no live requests or human approvals. Docker is absent from this WSL distro; one
bounded probe reported Docker Desktop WSL integration unavailable, no daemon loop.
The old /tmp verification paths were cleared externally. Recreated unchanged locked
Python 3.13 in `/tmp/market-technical-venv`; restoring pinned native PG17/pgvector
with the EXISTING build script to `/tmp/market-technical-pg17`. Do not mistake this
environment restoration for a RAG redesign or a newly verified Docker build.

Current additions: backend/technical_indicators.py and market_structure.py,
tests/test_technical_extended.py and test_market_structure.py. Next complete report/
dashboard/Technical Agent integration, then deterministic screener and full suite.
Keep December 10's four-agent/RAG provenance and independent-review limitations.

## Latest continuation — December 10 integrated financial filing application

**Resume here; December 9 below is historical.** D evaluation/review infrastructure,
longitudinal comparison, E Fundamental tools/evidence/cache/recovery, and F filing
APIs/workspace/offline demo/opt-in deployment are implemented. Independent human
relevance review remains pending and release-quality acceptance is FALSE. G native
tests/browser/HTTP/model/restore checks passed; current Docker image builds and
hosted CI are externally unverified. Do not restart ingestion, model selection or
vector storage. No new specialist agent was created.

### Final verification

**414 passed, zero failed/skipped, one upstream deprecation warning, 52.49s** in
the final full suite after all implementation changes. Final source-section
navigation passed the focused PostgreSQL/API/recovery group (12 tests, 7.18s) and
public-demo Chromium again. The model-backed release-quality command was actually
run with --check and exited 1 as expected: release accepted FALSE because independent
review is pending. This expected gate refusal is distinct from a test failure.
Git whitespace and unchanged-backtest byte diffs passed; CI YAML parsed.
The retained disposable PG17 cluster was stopped after verification; all data,
Linux environment and model assets retained. All temporary application servers and
browser processes were cleaned up. No hosted CI or current Docker build success.

### Earlier verification in this continuation

- Full suite: **412 passed, zero failed/skipped**, one upstream warning, latest
  55.55s. Two additional focused deduplication/capacity tests subsequently passed
  with the filing API/recovery group (**12 passed in 7.16s**). Final aggregate result
  is recorded below when complete.
- All five Chromium workspaces passed against a new random PostgreSQL application
  schema: technical, fundamental, valuation/comparison, research and new filing
  workspace. Filing checks cover explorer/sections, all three fixture strategies,
  exact evidence source, cutoff/amendment alignment, real offline research SSE,
  explicit valuation-context transfer, unchanged numerical controls, keyboard and
  mobile layout. Separate actual public-demo filing Chromium passed with existing
  rate limits and zero external browser requests. No browser execution errors.
- Original private recovery Chromium passed again on disposable PG17: private
  HTTP 200 lookup, stable research ID, real SSE recovery and completed replay.
- Actual public-demo HTTP smoke passed using the existing smoke suite on a fresh
  disposable app schema. No container success is implied by this native check.
- PG17.10/pgvector0.8.2 fresh/upgrade/repeat setup and actual custom dump/restore
  passed again, including restored vectors/corpus/model IDs. Real local ONNX
  acceptance passed: 384 dimensions, eight real tokenizer chunks; this run measured
  0.946s load, 250.3 short synthetic passages/s, 7.12ms query and 370000 KiB process
  peak RSS. Measurements are single-run acceptance, not production benchmarks.
- Existing backtest reproduced unchanged (-.6962% net, -.2165 Sharpe, 123 sessions,
  85 trades). News evaluation: 60/60 retrieval, 16/16 guardrails, 0/13 unsupported
  probes accepted. Pip check and pip-audit passed (no known vulnerabilities).
- Ordinary/automation, public-demo, standalone pgvector, and opt-in RAG + setup
  Compose configs validated. Python/new JavaScript syntax passed; final checks
  and whitespace/backtest diff results follow below.
- Exactly one bounded Docker readiness probe returned no daemon response within
  eight seconds (wrapper exit 1, no server version/detail). No repeated daemon
  troubleshooting, container/volume changes or current image-build success claim.

Diagnostic failures preserved: initial PG17 restart inherited host timezone and
four pre-existing UTC-hour assertions failed. Restored timezone=UTC on disposable
rag_test only; no assertion or financial formula changed. Initial old-runner parity
failed because an unavailable real-company demo unnecessarily added a filing read;
demo snapshot pinning/collection now applies only to DEMO, restoring original
financial parity. A new test fixture omitted required Plan.reason; corrected the
fixture. Browser mobile check found long filing IDs overflowing research metadata;
source controls and research ID text now wrap. No mobile assertion was weakened.

### Frozen evaluation and review

Preserved all v1 artifacts. New `data/evaluation/filings-v2.json` + SHA-256 freeze
six fictional filings/18 queries, development DEMO/DEMOL and held-out EDUCO,
before measurements. Includes future and similarly named issuer negatives,
amendment/longitudinal questions, missing sections and ambiguous wording.
`filings-v2-review.json` has 287 candidate judgments; all actual human grades and
reviewer names remain blank/pending. Follow `docs/filing-relevance-review.md` to
approve, reject or correct each grade. Never bulk-mark proposed grades approved.

Actual held-out (seven questions, one fictional issuer): all three strategies had
Recall@1/3/5/10=1, MRR=1, nDCG=1, precision@5=.2. Mean/p95 ms:
keyword 36.8/43.1, semantic 96.6/105.5, hybrid 50.5/64.1. Mean query embedding:
semantic 15.63ms, hybrid 8.52ms. All measured company/cutoff/excerpt violations
and duplicate IDs were zero; empty section checks passed. Development Recall@5:
keyword .567, semantic .617, hybrid .667; MRR .900/.900/.950. Full per-query
failures are retained in `data/processed/filing_retrieval_v2_evaluation.json`.
Multiple filing-specific positive labels interact with ordinary duplicate
suppression; explicit comparison preserves both sources. The tiny/easy held-out
set and agent-authored judgments are NOT real-issuer production accuracy.

Frozen gates: held-out Recall@5>=.80, MRR>=.75, zero security/integrity violations,
AND complete actual independent review. `--check` is expected to fail while review
is pending. Security violations fail the evaluator even without --check. No
embedding switch, reranker, model training or tuning on held-out v2 outcomes.

### Integration semantics

Fundamental alone owns filing_search/list/section/compare StructuredTools. Request
state pins corpus/model/methodology/parameters before graph execution (including
before durable validation); tools cannot alter original scope/cutoff or select
arbitrary SQL/URLs/versions. Two local retrieval slots and a shared locked local
model bound work. Calls use existing deadlines, budgets and duplicate-read cache.
Simple financial/definition routes preserve deterministic bypass behavior.

FilingPassage contracts validate exact canonical text/offsets, source/chunk/raw
hashes, source identity, accession/dates/section and methodology identities.
Qualitative output is deliberately attributed evidence-only: filing_quote or
valuation_context with exact eligible source spans. Arbitrary claims, unrelated
IDs, wrong companies and fabricated quotes are rejected. Exact matching is not
semantic entailment. Management statements remain attributed, never independent
proof of a competitive advantage. Valuation calculations and explicit numerical
assumptions are preserved; no forecasts/rates/cash flows are inferred from prose.

Cache identity includes pinned filing state/cutoff and versioned results. Recovery
reuses original corpus memberships and validates persisted filing evidence. New
publications do not change old research. Missing original snapshots yield bounded
partial results instead of replacement evidence. Tests exercised publication and
original-snapshot removal through actual PostgresSaver resume. SSE filing events
contain only status/count metadata. Existing provider attempts/accounting remain.

Read APIs: GET /filings/readiness, GET /filings/{ticker}, GET accession/sections,
POST /filings/search, POST /filings/compare, GET /filings/evidence/{id}. Typed,
bounded, request scoped, no ingestion/indexing/LLMs/downloads. Private routes use
X-Research-Key; public-demo forces fictional DEMO fixtures. No raw HTML download.
Fundamental → Business Research / Financial Filings provides source exploration,
search, filters, historical/amendment comparison and research/valuation transfer.
Ordinary search may deduplicate equivalent text; comparison reads aligned indexed
sections independently of top-k and preserves filing-specific provenance.
Missing passages never mean a risk disappeared; text changes are not materiality.

Offline demo uses labeled deterministic topic-bag fixture vectors, not BGE semantic
quality. No model assets or external calls are required. Existing normal base
images do not install optional inference dependencies. docker-compose.rag.yml
opts into dependencies/pgvector and a pre-existing read-only model bind mount.
The setup-profile rag-setup service is explicit; API startup never migrates or
downloads assets. Live filing readiness distinguishes keyword readiness from
missing/unverified/incompatible local model assets.

### Exact continuation / verification

Use the retained Linux Python and PG17 paths below. Before using the stopped
cluster, restart only it with UTC (same retained data, port 55447):

```bash
cd '/mnt/c/Users/Nathan Huang/ai-stock-intelligence-platform'
export PATH="/tmp/market-rag-pg17/bin:/home/nthuang/.nvm/versions/node/v20.20.2/bin:$PATH"
export PYTHON_DOTENV_DISABLED=1
export TEST_DATABASE_URL=postgresql://nthuang@127.0.0.1:55447/rag_test
pg_ctl -D /tmp/market-rag-pg17-data-20261209 -l /tmp/market-rag-pg17.log \
  -o '-h 127.0.0.1 -p 55447 -k /tmp -c timezone=UTC' start
/tmp/market-rag-clean-20261209/bin/python -m pytest -q
NODE_PATH=/tmp/valuation-browser/node_modules /tmp/market-rag-clean-20261209/bin/python -m scripts.check_application_browsers
NODE_PATH=/tmp/valuation-browser/node_modules /tmp/market-rag-clean-20261209/bin/python -m scripts.check_application_browsers --public-demo --harness filing
NODE_PATH=/tmp/valuation-browser/node_modules /tmp/market-rag-clean-20261209/bin/python -m scripts.check_research_resume
/tmp/market-rag-clean-20261209/bin/python -m scripts.check_application_browsers --public-demo --http-only
/tmp/market-rag-clean-20261209/bin/python -m scripts.evaluate_filings_v2 --model-directory /tmp/market-rag-bge-small --output /tmp/filing-v2.json
/tmp/market-rag-clean-20261209/bin/python -m scripts.check_filing_database --pg-bin /tmp/market-rag-pg17/bin
/tmp/market-rag-clean-20261209/bin/python -m scripts.check_filing_embeddings --directory /tmp/market-rag-bge-small
```

`docs/financial-rag.md` now contains exact safe native UI startup and opt-in Docker
commands, explicit model setup/ingestion/indexing, endpoint/workspace instructions
and limitations. No live SEC/provider calls were made. Do not run private live
DATA_MODE=live API during verification: it also enables existing market refresh.
No private .env, live database, existing Docker project/volumes, n8n credentials,
emails, commits, pushes or deployments were changed. CI was updated for filing
tests, public-demo Chromium and v2 model-backed evaluation, but not run remotely.

Next required outside actions: independent human relevance review; Docker daemon
restoration then isolated image builds/container smoke using documented new project.
No backend rebuild or additional retrieval technique is required. Future quality
work should broaden independently sourced/approved real-issuer judgments and
improve evaluation equivalence labels, not claim synthetic scores establish accuracy.

New files: backend/filings/{api,contracts,demo,service}.py; backend/static/filings.js;
frozen dataset/hash/review and measured v2 JSON; review instructions; optional RAG
Compose; setup/review/evaluation/application-browser scripts; filing Chromium;
tests/test_filing_{application,recovery}.py. Modified: agent state/tools/graph/
validation/cache/recovery/SSE/supervisor/synthesis, access/main/dashboard, retrieval
dedup option, Dockerfile, .env.example, CI and six required documentation files.
Suggested commits (none created):
1. `feat(filings): freeze review workflow and preserve longitudinal provenance`
2. `feat(agents): integrate scoped filing evidence and pinned durable recovery`
3. `feat(dashboard): add filing APIs, business research and offline demo`
4. `test(rag): verify integrated filing workflows and optional deployment`

## Latest continuation — December 9 financial filing backend

**Resume here.** Private recovery F is verified; do not repeat the broad audit or
valuation implementation. Milestones A/B/C backend capabilities are implemented
and exercised. A's Docker container acceptance remains externally unverified;
equivalent native PG17.10/pgvector0.8.2 acceptance passed. Milestone D has an actual
provisional synthetic baseline, not a human-reviewed release gate. E/F are not
implemented. G has backend regression/restore/model/audit evidence, not final
application release verification. The existing application and four-agent graph
remain functional, with no filing tools/API/UI enabled yet.

### Verified behavior and measurements

- Recovery Chromium passed three times across PG14 and PG17: original assertions,
  unchanged browser timeout, cold first lookup, private authorization, stable UUID,
  HTTP 200 resumable checkpoint, actual SSE resume and completed report replay.
  No browser execution errors. Latest PG17 cold lookup was about 1000ms.
- PG17.10/pgvector0.8.2: fresh/repeated explicit setup, existing app-schema upgrade,
  exact cosine, custom pg_dump/pg_restore, original company identity, immutable
  corpus hashes and restored embedding/model/corpus snapshots all passed.
  Actual artifact: `data/processed/filing_database_acceptance.json`.
- Final full regression: **402 passed, zero failures/skips, one upstream warning,
  57.73 seconds**, including the last page-furniture test. Full custom-format
  restore acceptance passed again afterward, including actual restored vector distance.
- Local inference and real WordPiece chunk acceptance passed. Latest warm-file
  measurement: 0.460s load, 252.0 short synthetic passages/s, 10.70ms query, peak
  process RSS 370060 KiB including subsequent long-chunk inference. Earlier cold
  run: 2.284s load, 180.3 passages/s. Do not call these corpus throughput benchmarks.
- Synthetic evaluation, 14 questions per issuer split: revised keyword/semantic/
  hybrid Recall@1=.929 and Recall@3/5/10=1.000. Evaluation MRR@10=.952/.952/.964;
  nDCG@10=.964/.964/.974. Mean latency=44.9/50.9/48.3ms; hybrid p95=53.7ms and
  query embedding mean=8.13ms. Zero measured company/cutoff violations, excerpt
  hash failures and duplicate IDs. Earlier-cutoff empty scopes passed all modes.
  Original strict lexical Recall@10=.143 is retained in the v1 baseline artifact.
  Labels are **agent-authored, NOT human reviewed**. Templates overlap across
  issuers, and this diagnostic was inspected during development. It is not a final
  held-out release benchmark. `--check` deliberately refuses release acceptance.
- Actual installed base + optional CPU dependencies: hash-locked install and pip
  check passed; pip-audit reported no known vulnerabilities. Base lock unchanged.
- Original backtest reproduced unchanged: -0.6962% net return, -.2165 Sharpe,
  123 sessions, 85 trades. News policy: 60/60 retrieval, 16/16 guardrails,
  0/13 unsupported probes accepted. Final byte-diff check is recorded below.
- Python compilation, changed JavaScript and native-build shell syntax passed.
  Standalone pgvector Compose configuration validated without starting containers.
  No hosted CI run or successful current Docker build is claimed.

Final cleanup: the two disposable PG14/PG17 clusters started by this continuation
were stopped; all cluster files, model assets and verification environments retained.
Temporary API/browser processes and hung read-only Docker probes were stopped.
Final backtest byte diff and Git whitespace check passed. Ordinary/automation and
standalone RAG Compose configurations passed validation. Existing Docker containers
were never started, stopped or rebuilt in this continuation.

Diagnostics preserved: a PG17 focused recovery run during native-build work had
one existing news crash-window test fail to raise its injected crash (40 passed).
It passed isolated without assertion changes (4.32s), and the subsequent full
PG17 suite passed all 401. No confirmed runtime defect follows from that transient.
Initial vector reflection failed on the qualified `public.vector` type; both
qualified/unqualified adapters are now registered and dimension metadata verified.
Real WordPiece acceptance caught standalone substring retokenization exceeding the
chunk budget; windows now recount exact substrings and shrink, without raising the
limit. Dedicated synthetic and actual-tokenizer checks cover the fix.

### What exists and what remains

The corpus schema is revision 1 (`sec_corpus` by default). It retains raw bytes,
canonical source text, offsets, sections, chunks and ingestion jobs, with foreign
keys to original financial companies/filings. SEC access is operator-approved,
monitored-company only, bounded to supported recent 10-K/10-Q/amendments, using
the existing lock/cache/budgets/pacing/cooldown. No live requests were made.
The index schema (`financial_rag`) explicitly upgrades infrastructure revision 1
to index revision 2. It retains immutable model manifests, vector(384) embeddings,
GIN full-text rows and complete corpus memberships. Index retries reuse prior
batches. Retrieval has shared pre-ranking filters, exact cosine, safe English
OR-term FTS, RRF, stable tie-breaking, deduplication and exact excerpt checks.
The current retrieval methodology is `exact-cosine-english-fts-or-rrf-v2`.

Next finish D: expand realistic and adversarial relevance fixtures, independent
human judgment review, new frozen held-out issuer/filing split, longitudinal/
amendment comparisons, and baseline-derived release gates with zero security and
historical violations. Do not describe current synthetic scores as real-issuer
quality. Then E: scoped Fundamental LangChain tools, bounded claim predicates,
filing evidence contracts, valuation context without numeric assumptions, and
cache/checkpoint/SSE integration pinned to original corpus/model/cutoff. Then F:
typed authenticated APIs, existing dashboard subtab, exact evidence inspection and
clearly labeled offline fixtures. Preserve four agents and deterministic routing.
Finally G: full release Docker/browser/public-demo checks and documentation.

### Precise continuation environment and commands

All following URLs are **disposable**. Linux Python 3.13 environment:
`/tmp/market-rag-clean-20261209`; assets `/tmp/market-rag-bge-small`; native PG17
binaries `/tmp/market-rag-pg17/bin`; data `/tmp/market-rag-pg17-data-20261209`.
The prior PG14 cluster remains `/tmp/valuation-pg-0rLtr3/data`, port 55443.
No production DB, private .env, existing Compose volume, stock-review service,
n8n credential, email, Git commit/push or deployment was changed.

```bash
cd '/mnt/c/Users/Nathan Huang/ai-stock-intelligence-platform'
export PATH="/tmp/market-rag-pg17/bin:/home/nthuang/.nvm/versions/node/v20.20.2/bin:$PATH"
export PYTHON_DOTENV_DISABLED=1
export TEST_DATABASE_URL=postgresql://nthuang@127.0.0.1:55447/rag_test
# If stopped: this starts ONLY the retained disposable cluster.
pg_ctl -D /tmp/market-rag-pg17-data-20261209 -l /tmp/market-rag-pg17.log \
  -o '-h 127.0.0.1 -p 55447 -k /tmp -c timezone=UTC' start
/tmp/market-rag-clean-20261209/bin/python -m pytest -q
/tmp/market-rag-clean-20261209/bin/python -m scripts.check_filing_database \
  --pg-bin /tmp/market-rag-pg17/bin --output /tmp/filing-database-check.json
/tmp/market-rag-clean-20261209/bin/python -m scripts.check_filing_embeddings \
  --directory /tmp/market-rag-bge-small
/tmp/market-rag-clean-20261209/bin/python -m scripts.evaluate_filings \
  --model-directory /tmp/market-rag-bge-small --output /tmp/filing-evaluation.json
NODE_PATH=/tmp/valuation-browser/node_modules /tmp/market-rag-clean-20261209/bin/python -m scripts.check_research_resume
```

`docs/financial-rag.md` has fresh setup, extension/index migration, model setup,
safe opt-in ingestion and indexing commands. Ingestion requires real SEC identity
and explicit operator approval; do not run live examples merely to verify code.
No migrations or indexing run on API startup. Ordinary existing startup remains
`PYTHON_DOTENV_DISABLED=1 DATABASE_URL=OPERATOR_APPROVED_MIGRATED_URL DATA_MODE=demo
DEPLOYMENT_MODE=local python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`.
That starts the existing application, not a filing dashboard. Never substitute an
existing live URL into acceptance scripts.

Files added: `backend/filings/{__init__,embeddings,infrastructure,storage,parsing,
indexing,retrieval,ingestion}.py`, model manifest; six filing setup/ingestion/model/
database/evaluation/native-build scripts; five filing test modules and synthetic
fixture JSON; four measured acceptance/evaluation JSON artifacts; optional
embedding requirements/lock; standalone disposable Compose; `docs/financial-rag.md`.
Files updated: recovery Python/Chromium helpers, CI, .env.example, ignore files,
README, financial RAG plan, fundamental/agent docs and this handoff.

Suggested separate commits (none created):
1. `fix(research): diagnose and verify private browser recovery`
2. `feat(filings): add immutable SEC corpus and pinned local CPU embeddings`
3. `feat(retrieval): add versioned pgvector indexing and scoped hybrid search`
4. `test(filings): record provisional retrieval and database acceptance`

## December 9 recovery gate — verified

### Financial RAG progress (in progress; not a release claim)

Implemented opt-in corpus storage revision 1, bounded SEC primary-document CLI,
visible HTML parsing, section-local exact-span chunks, immutable source versions,
amendment links and pinned offline ONNX inference. Corpus persistence deliberately
does not require pgvector: source preservation must remain independently usable.
The extension has its own explicit setup; neither setup runs at API startup.
Application migrations remain revisions 1/2, unchanged; corpus lives in a separate
schema with foreign keys to original company/filing identities.

Focused results so far: parser/model contracts **30 passed in 2.86s**; actual PG14
corpus/ingestion checks **13 passed in 8.15s**, including app-schema preservation,
drift refusal, source versions, amendments, incremental processing, budgets and
hash-failure recovery. Initial corpus runs caught a search-path reflection error;
fixed by querying actual pg_constraint identities, with no relaxed FK checks.

Local embedding acceptance completed: BAAI/bge-small-en-v1.5 revision
5c38ec7c405ec4b44b94cc5a9bb96e735b38267a; ONNX Runtime 1.32.0/tokenizers 0.23.3;
384 dimensions, CLS/L2, query instruction only. Real measured results committed at
`data/processed/filing_embedding_acceptance.json`: 2.28s load, 180.3 short synthetic
passages/s, 10.5ms single query, 284632 KiB process peak RSS. Single-run short-input
acceptance, not a corpus benchmark. All model artifacts hash verified. Optional
requirements-embeddings.lock resolved against unchanged base lock and installed
with --require-hashes; pip check passed. Model assets reside only in
`/tmp/market-rag-bge-small`; downloading is an explicit setup command.

Docker API is unresponsive both through WSL and Windows. A standalone immutable
PG17/pgvector image is pinned in docker-compose.rag-test.yml, leaving existing
Compose/database images alone. Registry metadata confirms PG17.10, pgvector0.8.2.
A native PG17.10/pgvector0.8.2 verification build under /tmp is in progress.
Do not claim extension/restore success until check_filing_database has passed.

NOT YET IMPLEMENTED: embedding persistence/indexing, production lexical/vector/RRF
retrieval, retrieval evaluation, filing agent tools, API/dashboard/offline filing
demo, filing-aware cache/recovery integration. Four-agent runtime remains unchanged.

Checkpoint F's private browser recovery check now passes twice with the original
assertions and Playwright timeout unchanged. Instrumentation captures allowlisted
checkpoint HTTP fields, fixture lifecycle, frontend failure status, browser errors,
authentication mode and sanitized isolated-server logs. No key or DSN is printed.
Both runs: interrupted fixture; HTTP 200, resumable=true, completed=false,
expired=false, compatible=true; identical research UUID at fixture/lookup/resume;
real SSE recovery followed by HTTP 200 completed=true and completed replay; no
browser errors. The fixture was freshly created in random disposable schemas.

The previous timeout did not reproduce. No authentication, database, retention or
frontend defect was established. Measured first cold checkpoint lookup was 19,555 ms
with the mounted virtualenv and 2,531 ms using Linux-local dependencies. This is
evidence of environment-sensitive lazy import latency, not proof of the old run's
unrecorded cause. No runtime behavior, timeout or recovery assertion was weakened.
An initial diagnostic attempt instead failed because default WSL Node was obsolete;
the helper now checks Node >=20 before opening a DB. Node v20.20.2 passed.

Affected PostgreSQL recovery/streaming/authentication/valuation suite: **62 passed,
zero failures/skips, one upstream warning, 23.97 seconds**. Fresh Python 3.13.5
Linux-local environment installed both unchanged lockfiles with --require-hashes.
No live DB, private .env, provider or existing Docker service was modified.

Repeat from WSL with Node 20 on PATH:
```bash
cd '/mnt/c/Users/Nathan Huang/ai-stock-intelligence-platform'
export PATH="/home/nthuang/.nvm/versions/node/v20.20.2/bin:$PATH"
export PYTHON_DOTENV_DISABLED=1
export TEST_DATABASE_URL=postgresql://nthuang@127.0.0.1:55443/valuation_utf8
NODE_PATH=/tmp/valuation-browser/node_modules /tmp/market-rag-clean-20261209/bin/python -m scripts.check_research_resume
/tmp/market-rag-clean-20261209/bin/python -m pytest tests/test_database_integration.py tests/test_research_streaming.py tests/test_valuation.py -q
```

The retained disposable cluster is `/tmp/valuation-pg-0rLtr3/data`; restart with
explicit port 55443 and UTC as documented below. Linux-local environment is
`/tmp/market-rag-clean-20261209`; mounted `.venv` remains unchanged. Docker readiness
currently times out; do not claim pgvector container verification yet.

## Checkpoint A — contracts and methodology completed

Preserved the four existing domains and committed LangGraph baseline (6439924).
Added strict, provider-independent valuation contracts, explicit FCFF/WACC vs FCFE/cost
of equity separation, required enterprise bridge assumptions, finite numeric bounds,
consistent currency units and dated references. Focused contract tests: **17 passed**.
Methodologies and existing data gaps are documented in docs/valuation.md, checked against
CFA Institute and Damodaran references. Existing CFO-minus-capex is never relabeled FCFF.
No dependency or database change is required. Checkpoints B/C calculation services and
numerical tests are in progress; next integrate stored inputs, APIs, comparison, UI and
Fundamental tools. Preserve the 305-test baseline and all recovery/evidence protections.

## Checkpoints B and C — deterministic calculations completed

Focused valuation suite: **24 passed**, zero failures/skips. Includes perpetuity identity,
FCFF bridge, FCFE separation, year-specific growth, negative cash flow/equity, sensitivity
invalid cells, reverse round trip/no-root/iteration bounds, multiple valuation, DDM and
margin-of-safety denominators. All client inputs are explicitly assumptions/hypothetical.
No external provider, framework or new package is required by the valuation engine.

Checkpoint D in progress: read-only input preparation, comparison service and FastAPI
routes are implemented but not yet verified. Stored data gaps remain explicit; no automatic
FCFF/FCFE is fabricated. Next verify APIs/lineage, add the valuation workspace, then integrate
a scoped Fundamental tool using request-owned assumptions, followed by full regression.

## Prior completed modernization handoff

# Research modernization handoff — December 2, 2026

## Continuation baseline

The production workflow is already a compiled LangGraph StateGraph, with scoped
LangChain tools and ChatGroq. Do not replace it with the historical custom runner.
The previous interrupted PostgreSQL/migration/agent test session completed with
**73 passed in 62.09 seconds**. Hash-locked installation in the existing Python 3.13
environment and `pip check` passed on continuation. The fresh focused baseline passed
73 tests in 85.48 seconds.
The working tree was clean at continuation (HEAD `9309cde`).

The continuation completed checkpoint recovery/accounting/security tests, explicit bounded
retention maintenance, actual graph SSE events and dashboard progress/resume.
Checkpoint schema setup remains explicit; no live database setup or cleanup was run.
All PostgreSQL verification uses the disposable localhost port 55441 instance.

## Verified milestone: checkpoint recovery, retention and SSE

Focused clean-environment suite: **128 passed, zero failures/skips**, one upstream
Starlette/AnyIO deprecation warning, 32.17 seconds. Includes actual PostgreSQL setup,
recovery after collection/specialist/synthesis, early validation recovery, schema/version
checks, original cutoff/budget preservation, concurrent resume guard, retired-ID cleanup,
ambiguous provider slots, custom-runner parity and API/SSE access/cancellation tests.

Confirmed regression fixed: custom-event streaming with max_concurrency=1 deadlocked
because the event waiter occupied the only executor worker. Sequential execution now uses
two workers while conditional graph edges keep financial reads ordered. Diagnostic runs
were interrupted (19 passed in one, no failing assertion); the fresh 128-test run verifies
the fix. Original pre-event baseline was 73 passed in 85.48 seconds.

Clean Python 3.13 installation from requirements.lock with --require-hashes and pip check
passed. Both Compose configs passed. Docker image build failed with daemon HTTP 500 on
/_ping; no container success is claimed. Subsequent audit and full/browser verification results are recorded below.

Production SSE and dashboard progress/stop/resume are implemented. Streams are bounded,
connection-scoped and have no automatic replay. PostgreSQL checkpoints remain optional.
Physical cleanup is an explicit dry-run command by default; only disposable test schemas
have been cleaned. Current architecture documentation is updated; historical custom
architecture is archived in docs/custom-agent-architecture.md.

Crash-window/news/synthesis and browser verification followed this milestone.
Never rerun live migrations or provider calls without authorization.

## Full regression milestone

**304 passed, zero failed/skipped**, one upstream Starlette/AnyIO warning, 44.91 seconds
in the clean Python 3.13 environment with disposable PostgreSQL. Expanded coverage includes
crashes after reservation/before network, after response/before checkpoint, after specialist
checkpoint, during synthesis and during physical news retrieval; cross-connection advisory
locks and retention expiry. Original financial/backtest/news tests are included.

The clean environment's bootstrap pip 25.1.1 had known advisories. Fixed with hash-pinned
pip 26.3 in requirements-bootstrap.lock, installed before requirements.lock in Docker/CI.
Repeat audit: no known vulnerabilities. No application package version changed. The actual
research SSE Chromium harness passed after opening its collapsed event panel in the test.
Real durable resume, technical, fundamental and research browser checks subsequently
passed, including mobile views. Isolated public-demo HTTP smoke also passed.

## Final verification and operational handoff

Final suite: **305 passed, zero failed/skipped**, one upstream Starlette/AnyIO deprecation
warning, **40.20 seconds**. Final extra regression verifies that a crash before validation
cannot reset the accepted cutoff, request limits or retention age, even if model enablement
changes before recovery. Full suite includes original backtest reproduction, financial
calculations, news policy, application migrations, provider accounting and API contracts.

- Clean Python 3.13 install: both hash-verified lockfiles installed successfully; pip check passed.
- Dependency audit: **85 packages, zero skipped, zero known vulnerabilities** after the pip fix.
- PostgreSQL: actual disposable database on localhost:55441; isolated fresh/versioned
  checkpoint setup, idempotence, incompatibility rejection, state recovery, locks, cleanup,
  application migration rollback/concurrency and ledger tests passed. No live DB touched.
- Chromium: technical, fundamental, research SSE, and private durable resume/completed
  replay passed. Private recovery uses random test-created application/checkpoint schemas
  and a temporary API; the harness removes only those schemas afterward.
- Public-demo HTTP smoke passed against the isolated port-18059 API.
- News evaluation: **60/60 retrieval cases, 16/16 guardrails, 0/13 unsupported probes accepted**.
- Python compilation, pip check, git diff whitespace check and both Compose configs passed.
- Original stock/benchmark fixtures and committed backtest output are unchanged.
- Docker build attempted: daemon HTTP **500 on /_ping**; version check also returned 500
  on `/v1.51/version`. Image build/container smoke remain unverified. No existing containers,
  volumes, stock-review environment or n8n credentials were changed.

Diagnostic failures are not hidden: the first sandboxed baseline could not reach localhost
PostgreSQL (1 failed, 12 setup errors, 60 passed); the authorized host run passed all 73.
Custom SSE initially deadlocked sequential execution; interrupted diagnostic runs exposed
the waiter-worker issue, corrected before the successful full runs. The first browser
assertion read innerText from a collapsed details panel; opening the panel fixed the harness.
The initial clean-environment audit found bootstrap pip advisories; the final pinned audit
is clear. These are resolved; only Docker verification remains externally blocked.

### Changed files in this continuation

- Runtime: backend/agents/{graph,checkpointing,durability,budgets}.py; new
  backend/agents/{events,streaming,retention}.py; backend/{main,access}.py.
- Dashboard: backend/static/dashboard.html.
- Tests: tests/{test_database_integration,test_api}.py; new tests/test_research_streaming.py;
  scripts/check_research_dashboard.cjs; new scripts/check_research_resume.{py,cjs}.
- Dependencies/CI: new requirements-bootstrap.lock; Dockerfile; .github/workflows/ci.yml;
  .env.example. Existing application requirements.txt and requirements.lock pins are preserved.
- Documentation: README.MD, docs/agent-architecture.md, this handoff, and the new explicitly
  superseded historical docs/custom-agent-architecture.md.

### Safe setup and verification commands

Run from the repository with Python 3.13. Substitute a **disposable/approved** database;
do not paste a live URL into these test commands. Private .env is not needed.

```bash
export PYTHON_DOTENV_DISABLED=1
.venv/bin/python -m pip install --require-hashes -r requirements-bootstrap.lock
.venv/bin/python -m pip install --require-hashes -r requirements.lock
.venv/bin/python -m pip check
export TEST_DATABASE_URL='postgresql://USER@127.0.0.1:PORT/DISPOSABLE_DB'
.venv/bin/python -m pytest -q
.venv/bin/python -m compileall -q backend scripts tests
.venv/bin/python -m scripts.evaluate_news --check --output /tmp/news-evaluation.json
# Existing isolated Playwright installation or a separate npm prefix:
NODE_PATH=/path/to/browser/node_modules .venv/bin/python -m scripts.check_research_resume

docker compose --env-file .env.example --profile automation config --quiet
docker compose --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml config --quiet
docker compose --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml build api
```

For optional private durable operation, first select an operator-approved application DB
with its existing application schema. The following setup only creates/verifies the
separate checkpoint schema; it never runs implicitly at startup:

```bash
export DATABASE_URL='postgresql://USER@127.0.0.1:PORT/APP_DB'
export RESEARCH_CHECKPOINT_SCHEMA=research_graph
.venv/bin/python -m backend.checkpoint_migrations
export RESEARCH_CHECKPOINTS_ENABLED=true
export RESEARCH_CHECKPOINT_RETENTION_DAYS=7
export DATA_MODE=demo DEPLOYMENT_MODE=local RESEARCH_LLM_ENABLED=false NEWS_ENABLED=false
# Supply RESEARCH_API_KEY via your secret manager/shell; never commit it.
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 18059
# Separate shell, same approved DB/schema configuration; default is dry run:
.venv/bin/python -m backend.agents.retention --limit 100
# --apply deletes expired checkpoint payloads only; run after operator approval.
```

For public demo use DATA_MODE=demo, DEPLOYMENT_MODE=public_demo and
RESEARCH_CHECKPOINTS_ENABLED=false with the existing seeded demo database. Live model
research additionally requires explicit RESEARCH_LLM_ENABLED=true and GROQ_API_KEY;
none was exercised here. Research requests use X-Research-Key. NEWS_ENABLED/TAVILY_API_KEY
remain separate opt-in controls. Never use live-provider calls to run automated checks.

CI installs both hash-locked dependency files, runs the PostgreSQL full suite, backtest/news
verification, Compose and isolated Docker demo checks, three dashboard Chromium harnesses,
and the new private-recovery browser harness against its PostgreSQL service. The remote
GitHub Actions job itself was not executed here. Local scripts used the clean verification
environment `/tmp/market-langgraph-clean-20261202` to avoid slow Windows-mounted imports.

### Remaining limitations and precise continuation

No functional migration milestone is pending. Once Docker is healthy, rerun the documented
image build and isolated demo/HTTP/browser checks; do not modify existing stock-review
containers or delete volumes. Optional live provider quality checks need explicit approval.
External LangSmith tracing remains intentionally disabled, with local structured events
and counters retained. There is no durable SSE event replay, automatic reconnect or hard
kill of in-flight DB/network work. Resume is explicit and conservatively skips ambiguous
provider attempts; exactly-once external execution is not promised. The original deadline
includes downtime. Shared-key authorization is single-operator, not multi-tenant ownership.
Legacy /ask and summary Groq limits are separate from research budgets. Minimal retired-ID
accounting tombstones remain indefinitely; never delete them with generic cache expiry.

The temporary port-18059 API and disposable PostgreSQL cluster were stopped after verification;
the cluster files and records were retained.

No commits, pushes, deployments, live schema changes or private .env edits were performed.
Suggested commit: `feat(research): complete durable LangGraph recovery and SSE terminal`

## Historical pre-framework handoff (superseded architecture)

# Research development handoff — December 1, 2026

## Current milestone — checkpoints 3–5 implemented; checkpoint 6 verification

Specialists now use the configured Groq model to select evidence, predicate-validated
interpretations, and one scoped follow-up tool. The server renders numerical facts and
explanations; synthesis organizes validated findings and preserves contrary observations.
News uses existing filtering/excerpts with shared per-physical-request accounting.
Current cached valuations are distinguished from explicit historical cutoffs.

Persistent LLM reservations, token accounting, observation-aware report caching,
cross-worker deduplication, PostgreSQL parallel evidence reads, cooperative deadlines,
and partial results are implemented without schema changes. Live generation is opt-in;
no SDK retries or nested legacy model-generation calls are reachable through this workflow.
The new private live `/research/analyze` endpoint and AI Research Terminal are integrated.
Offline fallback execution is clearly labeled, with a synthetic DEMO financial example.

Tests so far: focused existing workflow/news **80 passed**; initial new specialist/budget
suite **19 passed**. Final full suite against disposable PostgreSQL: **277 passed,
zero failed/skipped**, 69.26 seconds, two existing test-client deprecation warnings.
This includes migration, persistent budget, parallel collection, backtest and news-policy
regressions. The initial isolated PostgreSQL run had four existing timezone assertions
fail because initdb inherited Los Angeles time; configuring only the disposable databases
to UTC (matching the expected environment) resolved them. No application formula changed.
News policy evaluation: **60/60 cases, 16/16 guardrail checks; 0/13 unsupported probes
accepted**. Separate backtest-focused tests: **7 passed**. Python compilation, dependency
check and both Compose configuration checks passed.

Research Chromium browser test passed using the existing isolated browser installation.
Existing technical and fundamental Chromium checks and the offline HTTP smoke test also passed. The vulnerability audit checked 61 installed project packages, zero skipped, with no known vulnerabilities. Docker build was
attempted but the daemon returned HTTP 500 on `/_ping`; no image build or Docker smoke
success is claimed. The existing stock-review containers/volumes were not changed.

See [current architecture and API contract](agent-architecture.md). Relevant new modules:
`analysts.py`, `validation.py`, `synthesizer.py`, `provider.py`, `cache.py`; shared state,
workflow, tools and budgets were extended. Also changed: news guard/cache adapter,
access control, main API, dashboard, `.env.example`, Compose environment wiring, tests, smoke/browser scripts and CI.
No installed project dependency, migration, private configuration or backtest fixture changed.

### Local verification / startup

```bash
.venv/bin/python -m pytest tests/test_agents.py tests/test_agent_research.py -q
# Use ONLY a disposable database for this command:
TEST_DATABASE_URL=postgresql://USER@127.0.0.1:PORT/TEST_DB .venv/bin/python -m pytest -q
.venv/bin/python -m compileall -q backend scripts tests
.venv/bin/python -m pip check
.venv/bin/python -m scripts.evaluate_news --check --output /tmp/news-evaluation.json
# Start against an already migrated and seeded development database:
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
# Browser tools require an installed Playwright/Chromium outside project dependencies:
TEST_BASE_URL=http://127.0.0.1:8000 node scripts/check_research_dashboard.cjs
```

Live model use requires explicitly enabling `RESEARCH_LLM_ENABLED`, existing Groq
configuration, and `X-Research-Key`. No live calls were made during development.
Do not treat mocked model tests as evidence of real-model research accuracy.

### Exact continuation

Finish any unverified checkpoint-6 deployment checks after Docker is healthy: build,
isolated portfolio-demo HTTP/browser smoke, and hosted CI. Do not touch live volumes.
Then assess the finite interpretation catalog against carefully labeled provider examples;
expand predicates and concepts only with supporting data and adversarial validation tests.
Hard cancellation of running DB calls and broader open-ended business narratives remain
limitations. Do not replace the bounded model boundary with unconstrained prose generation.
Suggested commit: `feat: add grounded research specialists, budgets, cache and terminal`.

## Checkpoint 2 record — December 1, 2026

Implemented `backend/agents/{state,supervisor,tools,budgets,graph}.py` and package init,
plus focused tests in `tests/test_agents.py`. See [architecture and local invocation](agent-architecture.md).
The workflow is deterministic and read-only: typed state, conditional domain selection,
closed tools, shared cutoff, bounded history follow-ups, deduplication, atomic request
budgets, partial results, and serializable execution events. Existing `/ask` is unchanged.
LangGraph resolved without pin conflicts but proposed 20 extra packages; a small Python
workflow was selected for this bounded acyclic milestone. No packages were installed.

News is explicitly unavailable in this workflow until shared provider accounting exists.
Model-backed specialists and synthesized findings are not implemented. No new endpoint,
migration, dashboard, provider configuration, or Docker changes were introduced.
Resume at checkpoint 3 using the new contracts; checkpoints 3–6 remain outstanding.
Do not mistake cooperative deadline checks for interruption of running database reads.

Checkpoint-2 verification: **243 passed, 9 PostgreSQL checks skipped, zero failures**
in 78.44 seconds; two existing test-client deprecation warnings. The first focused run
passed 29 tests; the full run includes all 30 final agent-foundation cases. Compilation,
`pip check`, and `git diff --check` passed. Existing backtest reproducibility and news-policy
checks passed within the suite. PostgreSQL, Docker, browser, and live-provider checks were
not repeated; no schema, API, or UI changes require migration in this increment.

Next concrete work: add specialist findings and stable observation evidence IDs to the
existing state; validate financial values, units, companies, dates, and source references
before synthesis. Wrap the existing news/excerpt pipeline only when all nested calls can
be charged to a shared budget. Add model-backed interpretation using the configured Groq
model with deterministic fallback; do not advertise the present evidence collector as
completed analyst intelligence. Preserve the current tests and add evidence-injection,
unsupported-number, partial-domain, and conditional-follow-up cases before checkpoint 4.

Suggested commit: `feat: add bounded financial research workflow foundation`.

## Checkpoint 1 record

Checkpoint 1: deterministic routing foundation. No agent orchestration, new dependencies,
database schema changes, or comprehensive research endpoint has been introduced.

`POST /ask` recognizes stored technical, fundamental, price, and quantitative metrics.
Simple definitions bypass financial reports and all external providers. Explicit news
requests retain the existing grounded research path and citation/excerpt validation.
Unqualified comparison requests no longer trigger broad quantitative keyword matching.
The existing engines own every indicator and accounting calculation.

This increment adds up to four metrics per request, shared per-request report reuse,
combined structured components, fundamental source merging, and optional `period`
(`annual`, `quarterly`, `ttm`) and timezone-aware past `cutoff` fields. Natural-language
`as of YYYY-MM-DD` means end of that New York calendar day. Technical/fundamental
services enforce their existing historical semantics; price replay uses current stored
revisions and explicitly discloses that limitation. Quantitative cutoffs select the last
completed exchange session. “This week” counts exchange sessions from Monday through
the analysis session, anchored to the latest stored date when no cutoff is provided.
Stale stored data is labeled; this never silently refreshes a provider.

Examples:

- `Apple RSI and MACD as of 2026-01-02`
- `Microsoft revenue and free cash flow` with `period: annual`
- `Apple beta and volatility this week as of 2026-01-02`
- `Compare Nvidia and Microsoft's closing prices`
- `What does RSI and MACD measure?`

Unsupported/missing metrics and ambiguous moving-average families return clarification
or unavailable results. At most four companies are accepted for non-quantitative
numerical requests; existing bounded monitored-universe risk ranking remains supported.
Mixed SMA/EMA requests currently require separate questions. Supported metric aliases
are explicit; this is not a general natural-language parser. Historical news retrieval,
rich investment-thesis questions, and cross-domain analyst interpretation remain pending.
The dashboard has not yet been updated to render all structured financial contexts.

## Verification

Initial focused API/quantitative/research run: **77 passed**, two upstream test-client
deprecation warnings. Full suite and final focused verification results are recorded below.
All provider interactions in tests are mocked. Existing fixture-based backtest and news
policy tests are included in the full suite. No live-provider validation is claimed.
PostgreSQL integration checks require a disposable `TEST_DATABASE_URL`; no live database
migration was performed. Docker/browser verification was not repeated for this API-only
milestone. Prior November 30 fundamental verification remains a separate historical result.

Commands (from the repository root):

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest tests/test_api.py tests/test_quantitative.py tests/test_research.py -q
.venv/bin/python -m compileall -q backend
.venv/bin/python -m pip check
# Start only against an already configured, migrated development database:
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

No new environment variables are required. Existing database/provider configuration
still applies to the original news research path.

## Checkpoint 1 continuation (superseded by checkpoint 2 above)

Begin checkpoint 2 by reading this handoff, `backend/question_routing.py`, the `/ask`
handler, schemas, and existing evidence/cache services. Preserve the deterministic
bypass and its tests. Implement validated research state, a read-only typed tool registry,
a deterministic supervisor, and bounded orchestration. Verify dependency compatibility
before choosing LangGraph; a small Python orchestrator is acceptable if justified.
Do not represent tool execution as LLM-generated analysis.

Remaining checkpoints:

2. Typed state, tools, supervisor, basic conditional orchestration.
3. Technical/fundamental/news/risk analysts and synthesis with validated financial evidence
   IDs, units, dates, numerical claims, and existing exact news excerpts.
4. Persistent concurrency-safe LLM reservations, shared request budgets, deduplication,
   observation-aware caches, deadlines, bounded recovery, and partial failures.
5. Comprehensive research API and dashboard; expose real statuses and financial contexts.
6. Clearly labeled offline workflow cases, isolated PostgreSQL/migration checks, Docker and
   browser verification, CI, and complete architecture documentation.

Keep specialist execution conditional, reuse the configured Groq model, and count nested
provider calls against shared budgets. Current news budgets are not a substitute for the
pending shared agent/LLM limits. No claims of improved model accuracy have been established.
Do not migrate the live database, modify private `.env`, send Gmail, or commit/deploy.

Final checkpoint-1 full suite: **213 passed, 9 skipped, 0 failed** in 89.51 seconds;
two upstream test-client deprecation warnings. The nine skips are PostgreSQL integration
checks without `TEST_DATABASE_URL`. The first full run exposed a cross-year weekly-session
counting error (212 passed, 1 failed, 9 skipped); it was corrected and the full rerun passed.
Backtest fixture reproducibility and news-policy regression tests passed within this suite.
Python compilation, `pip check`, and `git diff --check` passed. No Docker/browser or isolated
PostgreSQL rerun was performed in this checkpoint. No live records or private configuration
were changed. Current modified files: `backend/question_routing.py`, `backend/schemas.py`,
`tests/test_api.py`, `README.MD`, and this handoff.

## December 8 continuation — partial verification work

Checkpoint D remains in progress; E/F are not complete. The initial working tree was
clean. Reviewed valuation input/API/comparison code and scoped agent integration.
Added HTTP tests for DCF contract validation, scenarios, sensitivity invalid cells,
reverse DCF, monitored input scope, historical cutoffs and public-demo restrictions.
Input candidates now retain underlying `input_periods`; CFO-minus-capex also exposes
its source records. No financial formula, dependency or configuration changed.

Verification is incomplete: two focused pytest invocations produced no output before
being interrupted. No passing test count is claimed for this continuation. The previous
305-test and 24-test counts above are historical, not verification of these edits.
No PostgreSQL, browser, Docker, dependency audit or full regression run was completed.

Resume with `PYTHON_DOTENV_DISABLED=1 .venv/bin/python -m pytest tests/test_valuation.py -q`.
First resolve test execution and any failing assertions, then extend HTTP coverage to
multiples/DDM/margin and aligned comparisons. Continue the requested dashboard and
request-owned agent integration before marking D/E complete. Complete F with disposable
PostgreSQL and offline browser/regression checks using the commands above. No live
migration, provider call, private .env change, commit or deployment was performed.

## December 8 dashboard continuation

D/E/F remain incomplete. Added a Fundamental Analysis valuation workspace with explicit
DCF inputs, candidate provenance inspection, hypothetical learning example, result tables
and projected/discounted cash-flow bars. Advanced methods use editable JSON templates and
existing APIs. Comparison tables preserve the complete service response. Research transfer
attaches explicit DCF assumptions to the next terminal request. No financial formula or
agent architecture changed. Added HTTP tests for multiples, dividends and margin of safety.

README now describes the actual primary/supporting domains and links operational docs;
its prior contents were archived in implementation-history.md, preserving earlier history.
Updated valuation, fundamental and architecture documentation.

Actual checks: JavaScript syntax, Python compileall, pip check, git diff whitespace and
Docker Compose config passed. Docker info failed because sandbox socket access is denied;
no image build succeeded. Focused pytest emitted 28 passing markers then stopped making
visible progress; that is NOT a completed suite or a passing count. Full pytest and news
verification were attempted with time bounds; see continuation report for final outcomes.
No disposable PostgreSQL or browser verification completed. No vulnerability audit ran.

Remaining: resolve test execution stall, run all API tests, replace advanced JSON editors
with dedicated accessible controls, improve sensitivity heatmap colors/base-cell selection,
add comparison charts and browser tests, verify research transfer/recovery/cache behavior,
then perform full offline regression and record final results. Existing scoped DCF tools
remain; additional numerical agent tools were not added. Do not mark D/E/F complete yet.

Safe continuation commands (no private .env loading):

```bash
PYTHON_DOTENV_DISABLED=1 .venv/bin/python -m pytest tests/test_valuation.py -vv
PYTHON_DOTENV_DISABLED=1 .venv/bin/python -m pytest -q
PYTHON_DOTENV_DISABLED=1 .venv/bin/python -m scripts.evaluate_news --check --output /tmp/news-evaluation.json
.venv/bin/python -m compileall -q backend scripts tests
.venv/bin/python -m pip check
docker compose --env-file .env.example config --quiet
```

Use only an explicitly disposable TEST_DATABASE_URL for integration tests. Startup against
an already configured development database: `.venv/bin/python -m uvicorn backend.main:app
--host 127.0.0.1 --port 8000`; visit `/dashboard`. No private .env, live migration, original
backtest fixture, provider credential, commit, deployment or Docker volume was changed.

Final verification note: news evaluation passed 60/60 retrieval cases, 16/16 guardrails,
0/13 unsupported probes accepted. Focused, full and narrowed pytest attempts were
interrupted without completed summaries; no new pass/failure/skip totals are claimed.

## December 8 diagnosed execution blocker and dedicated controls

Collection completed: 32 valuation tests collected in 45.21 seconds. A standalone
faulthandler import probe completed graph import in 58.77 seconds, showing repeated
importlib file reads from Windows-mounted site-packages. Startup silence is slow imports.
The later HTTP hang is separate: traceback stops at Starlette TestClient.__enter__,
AnyIO run_sync_from_thread waiting on a future while its asyncio loop waits in select.
A minimal socket.socketpair() fails with PermissionError errno 1 in the sandbox; a bare
AnyIO blocking portal (no application imports) then hangs and times out after 20 seconds.
Thus sandbox socket restrictions block TestClient's cross-thread event-loop wakeup.
No financial formula/test assertion was weakened. An outside-sandbox focused run follows.

Added dedicated labeled controls for independent scenarios, sensitivity axes/rates,
reverse growth bounds, P/E and EV/EBITDA, dividends and margin of safety. JSON is optional
inside a developer details panel. APIs remain authoritative. JavaScript syntax passed.
Charts, heatmap interaction and browser/regression verification remain incomplete.

If sandboxed execution stalls, run in a normal local terminal:
`PYTHON_DOTENV_DISABLED=1 .venv/bin/python -m pytest tests/test_valuation.py -vv -s -o faulthandler_timeout=30`.
Tests set DATABASE_URL to temporary SQLite unless TEST_DATABASE_URL is explicitly supplied;
keep that variable unset except when selecting a disposable integration database.

Outside-sandbox focused result: **32 passed, zero failures/skips, one upstream
Starlette/AnyIO deprecation warning, 64.18 seconds**. All valuation HTTP tests completed,
confirming the socket restriction diagnosis. This includes methodology, provenance,
cutoffs, demo restrictions, tool scope, hypothetical predicates and cache identity.
JavaScript syntax and diff whitespace checks passed after adding dedicated controls.
Playwright is unavailable on the default Node module path; browser verification not run.
Full offline suite is being run outside the sandbox; no disposable PostgreSQL supplied.

Full offline regression completed outside sandbox: **311 passed, 27 skipped, zero
failures, one upstream warning, 112.74 seconds**. No TEST_DATABASE_URL was supplied;
PostgreSQL-dependent coverage remains unverified in this run. Existing backtest/news,
provider-budget/cache and streaming tests were included in the suite. Do not equate this
with the historical zero-skip PostgreSQL baseline. D/E/F remain incomplete pending charts,
heatmap refinement, browser/transfer verification and disposable PostgreSQL recovery tests.

Next continuation: preserve these diagnosis/results; do not repeat the broad audit.
Finish charts and heatmap/base-cell interactions, locate/install isolated Playwright,
run existing and new browser harnesses, then configure only a disposable PostgreSQL
TEST_DATABASE_URL and rerun the suite outside sandbox. Use the existing handoff Docker
commands manually if socket access is still restricted. No Docker/audit rerun occurred
in this continuation. Suggested commit: `feat(valuation): add financial controls and diagnose offline test execution`.

## December 8 final verification continuation

Implemented comparison metric charts, sensitivity labels/color scale/base marker, dedicated
financial controls and browser submission checks. CI now runs the valuation/comparison
harness with the same public-demo rate-window spacing as existing browser harnesses.
Added interrupted valuation checkpoint coverage: compare evidence derived from checkpointed
tool results before synthesis with final evidence IDs; preserve request assumptions/cutoff,
hypothetical classification, zero provider usage and completed replay.

Completed verification so far:
- Focused valuation plus new PostgreSQL recovery case: 33 passed, no failures/skips,
  one upstream deprecation warning, 218.48 seconds.
- Valuation/comparison Chromium passed against isolated local and Docker offline demos;
  includes FCFF/FCFE, provenance, scenarios, sensitivity/invalid/base cells, reverse,
  multiples/DDM/margin controls, comparison charts, mobile/keyboard, actual research
  request assumptions and hypothetical report with zero model/news attempts.
- Technical and fundamental browser harnesses passed. Research harness passed separately
  after public-demo rate reset. Initial combined runs hit rate limits/timeouts.
- Docker image builds and separate valuation-verification Compose project healthy;
  HTTP demo smoke passed. No existing project or volume modified/deleted.
- pip check passed; isolated pip-audit scan of project site-packages: no known vulnerabilities.
- News evaluation: 60/60 retrieval, 16/16 guardrails, 0/13 unsupported probes accepted.
- Compilation, JavaScript syntax, Compose configuration and whitespace checks passed.

Diagnostic failures retained: initial SQL_ASCII disposable cluster caused 14 checkpoint
setup errors (324 passed); UTF-8 database resolved these. Next full run had 338 passed
and one incorrect new test assertion (evidence is materialized at synthesis, not before).
Corrected the assertion without weakening the evidence-ID invariant; focused rerun passed.
Initial browser assumptions about float text, sensitivity axis and ambiguous selectors were
corrected. Direct PostgreSQL upsert cannot load SQLite; committed CSV rows were instead
inserted directly into the temporary SQLite browser database, without provider requests.

Financial limitations unchanged: no inferred FCFF/FCFE, missing tax/financing inputs stay
unavailable, assumptions remain hypothetical, periods/currency must match, no predictions.
RAG design is planning-only in financial-rag-plan.md; no extension or embedding dependency
was installed in the application. Final full PostgreSQL and private recovery results follow.

Final full suite: **339 passed, zero failed/skipped, one upstream warning, 244.16 seconds**
using only disposable UTF-8 PostgreSQL on localhost:55443/valuation_utf8. This includes
original backtest reproducibility, migrations, budget accounting, LangGraph recovery,
SSE and the new valuation checkpoint case. Original fixtures/output are unchanged.

Repeat commands outside the restricted socket sandbox (database must be disposable):

```bash
PYTHON_DOTENV_DISABLED=1 TEST_DATABASE_URL=postgresql://nthuang@127.0.0.1:55443/valuation_utf8 .venv/bin/python -m pytest -q
NODE_PATH=/tmp/valuation-browser/node_modules TEST_BASE_URL=http://127.0.0.1:18002 node scripts/check_valuation_dashboard.cjs
# Allow public-demo rate window to reset between browser harnesses.
/tmp/valuation-audit/bin/pip-audit --path .venv/lib/python3.13/site-packages
docker compose -p valuation-verification --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml up --build -d --wait api
docker compose -p valuation-verification --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml exec -T api python -m scripts.smoke_test --base-url http://localhost:8000
```

No production deployment or remote CI run is claimed. Do not delete retained disposable
volumes with cleanup commands. Suggested commit: `feat(valuation): verify dashboards, durable research and offline demo`.

Checkpoint D implementation and valuation/comparison browser verification complete.
Checkpoint E explicit DCF agent integration verified by scoped/evidence/cache tests and
actual browser SSE submission/report assertions. No extra agent or hidden assumptions.
Checkpoint F core verification complete (339 tests with PostgreSQL, all four workspace
browser harnesses, Docker smoke/build, audit, backtest/news). Separate private browser
recovery helper initially exceeded its one-minute startup window due to slow mounted
imports; changed only its test harness to a bounded 180-second wall-clock deadline and
reran. Keep its final outcome distinct from the passing PostgreSQL recovery unit tests.

### Final status and remaining check

D and E complete for implemented valuation scope. F remains open for one separate private
recovery browser failure: after extending startup to 180 seconds, API startup completed,
but scripts/check_research_resume.cjs:14 timed out waiting for `Saved checkpoint available`.
Do not label this as an established environmental-only failure; the displayed status and
checkpoint lookup response must be captured next. All 339 pytest cases (including durable
valuation recovery) and four standard workspace browser harnesses passed. No core financial
regression is known, but full browser recovery closure is not yet established.

Next exact action: instrument the existing private helper's failed lookup with sanitized
HTTP status/detail and visible research-status output, rerun against disposable UTF-8 PG,
and resolve the observed cause without weakening authorization/recovery checks. Preserve
all completed verification; do not restart valuation implementation or broaden UI scope.
RAG plan exists but its implementation remains gated on closing this verification issue.

Final remaining command:
`NODE_PATH=/tmp/valuation-browser/node_modules PYTHON_DOTENV_DISABLED=1 TEST_DATABASE_URL=postgresql://nthuang@127.0.0.1:55443/valuation_utf8 .venv/bin/python -m scripts.check_research_resume`

The private helper cleaned up only its own random schemas and API process. Verification
Compose containers and temporary local API are stopped after this run; data/volumes retained.
Restart the retained disposable cluster before that command:
`/usr/lib/postgresql/14/bin/pg_ctl -D "$(cat /tmp/valuation-pg-location)/data" -l /tmp/valuation-pg-restart.log -o '-h 127.0.0.1 -p 55443 -k /tmp -c timezone=UTC' start`.

## December 11 · Research terminal redesign

### Checkpoint 1 — audit and navigation

Captured the running fictional Docker demo in Chromium at 1440×900, 1024×768 and 390×844 in [the before gallery](ux-review/before/contact.jpg). Inspected the chart, financial, filing, valuation, comparison, research, news, risk, screening and portfolio views. The original document put all workspaces in one scroll. On mobile, indicator controls filled the first screen. Filing and AI forms exposed keys and retrieval configuration, and Portfolio led with private account creation in public mode. Added hash navigation, separate research sections, shared surfaces and visible keyboard focus.

### Checkpoint 2 — company overview

Added the default price and financial overview, session-based chart ranges and a shared ticker/name selector. The overview reuses stored price, filing-period, technical and risk responses. Missing observations have explicit states. Historical workspace results are kept out of latest financial and technical summaries.

### Checkpoint 3 — research

Added a conversational question field, suggestions, compact and detailed presentation, searchable selections, evidence links and expandable exact provenance. Explicit domain and cutoff controls remain available. The existing stream, supervisor, checkpoint and authorization contracts are used.

### Checkpoint 4 — stock research

Technical chart settings, financial chart groups, filing search options and hypothetical DCF assumptions are accessible from dedicated research sections. Source identifiers and detailed calculation results are inspectable.

### Checkpoint 5 — supporting workflows

Moved news coverage, screening, comparison and portfolio into navigable views. Added coverage ranges, matched-filter chips, grouped comparison metrics and a sample portfolio landing flow.

### Checkpoint 6 — settings and accessibility

Moved access keys to session-only Settings controls. The public shell hides private recovery and transaction creation. Desktop/laptop navigation uses a rail and compact screen layouts use wrapping navigation. Source and control labels remain keyboard accessible. Post-change verification follows below.

## December 18 · Terminal verification

### 1 · Hosted failure resolved locally

GitHub job 150383276575 on c17ffa6 failed at check_screening_dashboard.cjs:29.
Reproduced the identical missing circle on disposable PostgreSQL 14. Both circle
layers were unchecked in the redesign. Restored confirmed pivots by default and
verified off/on redraw, patterns and transfers. PG17.10 / pgvector 0.8.2 screening
and technical Chromium runs passed. Failure output records source line, route,
error categories and endpoint statuses, with masked screenshots in CI and traces
only on the keyless fictional container. No hosted rerun yet.

Use WSL with PYTHON_DOTENV_DISABLED=1 DATA_MODE=demo, PATH prefixed by
/tmp/market-ci-31318/bin:/tmp/market-sentiment-pg17/bin:$HOME/.nvm/versions/node/v20.20.2/bin
and NODE_PATH=/tmp/market-browser/node_modules. This session's disposable
TEST_DATABASE_URL=postgresql://nthuang@127.0.0.1:55489/ui_verification belongs
only to /tmp/ui-verify-data. Recheck with
`python -m scripts.check_application_browsers --harness screening --harness technical`.
Next verify Overview in the fictional public harness.

### 2 · Overview

Chromium showed the actual June 30 fictional close, December 31 reporting period,
five stored articles and no trailing multiple. Added range inspection by pointer
and keyboard, dated summaries and four quick actions. The first focused public
run passed Home, ArrowRight and 21-session checks and found a selector collision
with filing suggestions. Scoped the handler and assertion to .actions. Repeat
`NODE_PATH=/tmp/market-browser/node_modules TEST_BASE_URL=http://localhost:18002 node scripts/check_public_dashboard.cjs` on a freshly rebuilt fictional API after the quota window.

### 3 · Company context

All eight private workspace harnesses passed on PG17. The shared picker now
retains comparison and multi-company sets, isolates comparison filters, clears
outdated single-company output and defers hidden reads. Personal assumptions,
domains, dates, portfolio and the last report survive navigation. Explicit row
transfers set their target context. The empty recovery fixture blocked visit()
while waiting for a company. Accepting the explicit empty state fixed that
without bypassing lookup. Private SSE resume and completed replay passed.
Next run the delayed-response and historical context regression with
`python -m scripts.check_application_browsers --harness research`.

### 4 · Research

Public browser and focused research, valuation and sentiment harnesses passed.
The new delayed MSFT response completed after AAPL without replacing it. Group,
domains, cutoff, completed report and valuation inputs survived. Switching report
length toggles validated sections without a request. The first citation opens
the exact evidence card. Reduced duplicate prose, retained exact analyst data
and warnings in Developer details, and labeled rule-based completion without
assuming offline execution. Next run `python -m scripts.check_application_browsers`
after the populated mobile chart and financial formatting changes.

### 5 · Financial workspaces

All eight browser harnesses passed again after the populated reviews. The
390 px chart now shows price and the beginning of volume in the first screen.
The first financial cards use reported income and revenue. DCF output highlights
hypothetical per-share value, forecast rows are formatted, article diagnostics
are collapsed and mobile holdings and screening results stack under their own
labels. Exact portfolio decimals and filing identifiers remain in details.
Next inspect small axis text, report warnings and the three populated layouts
using `TEST_BASE_URL=http://127.0.0.1:18002 node scripts/capture_observatory.cjs verified`.

### 6 · Presentation and accessibility

The private suite passed with lazy technical and fundamental initialization.
Confirmed keyboard focus and range changes, expandable research settings, and
chart resizing. Added accessible session navigation and separate timestamps
and diagnostic disclosures. Restored the missing automation fixture to the
Linux test copy after a 527/1 setup error. Full pytest rerun passed 528/528
with one Starlette deprecation warning. Next review the populated captures
using `TEST_BASE_URL=http://127.0.0.1:18002 node scripts/capture_observatory.cjs verified`.

### 7 · Responsive review

Captured and inspected 12 routes plus six result views at each size using the
fictional loopback preview. The [desktop](ux-review/verified/desktop.jpg),
[laptop](ux-review/verified/laptop.jpg) and [mobile](ux-review/verified/mobile.jpg)
sheets cover 1440×900, 1024×768 and 390×844. No page overflow, overlapping visible
controls or external browser requests. The first collision probe included hidden
controls in closed disclosures. Chromium checkVisibility now scopes it to rendered
controls. Fixed a split total on desktop and moved laptop transfer actions into
stacked rows. Chart, account amount and disclosure keyboard assertions passed.
Wide accounting and risk tables retain internal scrolling. No screen-reader
certification. Next run the CI browser block from .github/workflows/ci.yml,
including the public window after HTTP smoke and private recovery.

### 8 · Local regression

Python 3.13.18, Playwright 1.65.1, Node 20.20.2 and PG17.10/pgvector 0.8.2.
528 passed, zero failed/skipped, one dependency deprecation warning. Python
compilation and JavaScript syntax (including inline dashboard code) passed.
All three Compose configurations, isolated ui-verify-20261218 build, healthy
API/Postgres, public HTTP smoke and the workflow browser sequence passed.
No 429s, external browser requests or research provider attempts in the
fictional walk. The private eight, empty-schema cold lookup, resumed SSE and
completed replay passed. A simulated failure emitted sanitized JSON and a
masked PNG. Trace recording is restricted to the keyless CI public harness.

Original backtest and portfolio fixture compared byte-for-byte. Repeated
screening output matched. News policy passed 60/60 retrieval and 16/16
guardrails, zero external calls. Locked bootstrap, app and embedding audit
reported no known vulnerabilities. Native filing DB migration/dump/restore and
pinned embedding verification passed. Frozen retrieval succeeded for 18 queries
in each of keyword, semantic and hybrid, with zero company, cutoff or excerpt
violations. Independent review remains incomplete and release acceptance false.
No live data checks. Next recheck the final fictional image and follow the
[deployment guide](deployment.md) for the named demo. A hosted run on a new
commit remains required.

### 9 · Demo and documentation

Updated README, deployment, fictional acceptance and walkthrough. Use the
[dashboard guide](dashboard.md) and retain both existing screenshot sets.
The new gallery contains 54 populated PNGs and three review sheets. The final
image passed the public browser again. A second-company probe at all three
sizes found no clipped visible labels. The two duplicate section headings
are visually hidden for accessibility. Seven representative foreground and
background pairs measured at least 8.09:1 contrast. Changing company in Settings
triggered zero detail requests. Browser coverage is Chromium only.

For the existing fictional demo, from the repository root with port 18002 free:

```powershell
docker compose -p market-fictional-20261211 --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml config --quiet
docker compose -p market-fictional-20261211 --env-file .env.example -f docker-compose.yml -f docker-compose.demo.yml up --build -d --wait api
```

Open http://127.0.0.1:18002/dashboard. Verification used a different project
to keep the user's original demo and stock-review environments untouched.
No volume removal, private migration, provider exercise, commit or push.

#### Continuation

After reviewing the changes and creating a commit, run CI on its SHA. Confirm
both jobs and the private recovery step. Use
`gh run list --workflow ci.yml --limit 5` and
`gh run view RUN_ID --log-failed`. Only a successful run on the new SHA
establishes hosted success. The prior failure can be inspected with
`gh api repos/nthuang/ai-stock-intelligence-platform/actions/jobs/150383276575/logs`.

For another local run, use the current checkout with retained WSL tools if
present. Recreate missing /tmp dependencies using the Linux-local setup in
[sentiment and portfolio verification](sentiment-portfolio-verification.md).
Use the following only for this session's **existing disposable cluster**.

```bash
export PATH="/tmp/market-ci-31318/bin:/tmp/market-sentiment-pg17/bin:$HOME/.nvm/versions/node/v20.20.2/bin:$PATH"
export NODE_PATH=/tmp/market-browser/node_modules DATA_MODE=demo PYTHON_DOTENV_DISABLED=1
pg_ctl -D /tmp/ui-verify-data -l /tmp/ui-verify.log -o '-h 127.0.0.1 -p 55489 -k /tmp -c timezone=UTC' start
export TEST_DATABASE_URL=postgresql://nthuang@127.0.0.1:55489/ui_verification
python -m pytest -q
python -m scripts.check_application_browsers
python -m scripts.check_research_resume
pg_ctl -D /tmp/ui-verify-data stop -m fast
```

The public CI commands and required rate windows are in
[fictional verification](fictional-public-demo.md). Do not use an existing
private database as a substitute for a missing disposable cluster.

Final repeat after layout adjustments passed 528 tests in 98.98 seconds with
the same warning, the Docker public browser and HTTP smoke, all eight private
harnesses and recovery/replay. Stopped the temporary preview, disposable PG17
cluster and ui-verify-20261218 Compose services. Volumes retained. The user's
named demo has not been rebuilt. No hosted success is claimed.

## Yahoo pilot preflight (historical, superseded)

December 18, 2026. Approval covers one initial two-year daily Yahoo refresh
and one incremental repeat for AAPL, MSFT, NVDA, SPY and QQQ. **Blocked before
network access.** Zero live logical downloads and zero physical attempts.
No coverage, freshness, corporate action or real-dashboard claims. No SEC,
Groq, Tavily, RSS or Gmail contact. No live API, migration or reinitialization.

The documented WSL /tmp/market-sentiment-pg17-data cluster is absent, port
55447 has no listener, and no original pilot backup was found. The initialization
receipt in data/processed/fictional_pilot_preparation.json contains no rows.
The separate /tmp/ui-verify-data test cluster has no market_pilot_* database.
It was stopped after verification. Do not silently recreate the named database.

Confirmed audit gaps in scripts.approved_pilot included counting context rows
as downloads, losing adjusted and action metadata during OHLCV selection, no
transport ledger and no failure artifact. scripts.market_pilot now separates
logical downloads, bounded HTTP dispatches, writes and stored dates. It checks
the Yahoo chart identity, sessions, adjustment metadata and database results.
The extra 15-dispatch safety ceiling per stage is a local pilot choice. No
production provider budget changed. The market stage rejects unapproved extra
full-history downloads. See [approval matrix](live-provider-validation.md).

Offline regression on Linux Python 3.13.18, PostgreSQL 17.10, isolated random
schema in ui_verification. 80 passed in 31.01 s, one Starlette warning. Two
simulated passes per symbol, 100 synthetic sessions each, no duplicate dates,
overlap-only writes on repeat. Independent scalar checks covered SMA, returns,
volatility, beta, zero-rate Sharpe, drawdown and relative returns against both
benchmarks. Also checked RSI screen consistency and pre-close pivot/pattern
boundaries. These fixtures provide no issuer validation.

## Completed Yahoo pilot

December 18, 2026 Pacific. Both approved Yahoo passes are spent. **Do not run
init, market or a live API.** The following figures describe the Yahoo stage only. The later SEC stage is recorded below.
No SEC, Groq, Tavily, Yahoo RSS or Gmail requests were made.

The operator explicitly approved a replacement. The missing
`market_pilot_20261211_ready` was left untouched. In persistent WSL home storage
we created a dedicated PostgreSQL 17.10 cluster with pgvector 0.8.2, local
peer authentication, no TCP listener and a private socket on port 55491.
Only `market_pilot_20261218_recovery` was initialized through scripts.approved_pilot
(revisions 1 through 4, zero provider calls). Before fetching we checked the
data directory, database identity, isolated marker, exactly AAPL/MSFT/NVDA
active, empty portfolios and empty price history. SPY and QQQ are benchmarks.

### Transport and storage

Both invocations used scripts.approved_pilot, stage market. Times below are
UTC on December 19. Each invocation had a ceiling of 15 physical dispatches.

| Pass | UTC | Logical downloads | HTTP attempts | Details |
| --- | --- | ---: | ---: | --- |
| Initial | 04:56:41–43 | 5 | 12 | 1 expected cookie bootstrap 404, 1 crumb and 10 chart responses HTTP 200 |
| Incremental | 04:57:06–07 | 5 | 6 | 1 crumb and 5 chart responses HTTP 200 |

Total 10 logical and 18 physical. No redirects or cooldown. The repeat
refreshed observation timestamps for six sessions per symbol (Dec 11–18).
No changed OHLCV, overlapping adjusted prices or action discrepancies.
No added sessions or duplicate keys. Same-day overlap verifies idempotence,
not next-session append or a real vendor revision.

Each symbol covered all 501 expected sessions from 2024-12-19 through
2026-12-18 inclusive, the most recent completed session at ingestion.
2,505 unique bars, zero missing or extra sessions. All OHLC values positive
and within the high/low bounds, volumes positive and integral. Health counts
only the 1,503 equity bars and reported stale=false at verification.

| Symbol | Last close USD | Dividend events |
| --- | ---: | ---: |
| AAPL | 337.76 | 8 |
| MSFT | 452.15 | 8 |
| NVDA | 141.22 | 8 |
| SPY | 727.39 | 9 |
| QQQ | 677.90 | 8 |

No splits or capital gain events reported, so split handling remains untested
on live events. Applying each dividend factor (1 minus dividend divided by
prior close) to earlier observations reproduced adjusted close / close within
3.01e-7 absolute error. Adjusted prices and actions remain in private JSON.
Database analytics use stored price returns. These checks establish internal
consistency with Yahoo, without independent vendor or historical vintage data.

### Analytics and dashboard verification

Independent scalar calculations on stored closes matched SMA50, 21-session
price returns, maximum drawdowns and excess returns, plus 60-session sample
volatility, covariance beta and zero-rate Sharpe (252 trading days) against
both SPY and QQQ. Rounded results below use SPY for beta and excess.

| Equity | Return % | Excess pp | Annual vol % | Beta | Sharpe | Drawdown % | RSI14 | Structure | Pivots / patterns |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| AAPL | -4.17 | -3.78 | 22.66 | 0.51 | 0.21 | -8.92 | 45.36 | Mixed | 32 / 21 |
| MSFT | -11.04 | -10.66 | 33.82 | 0.94 | -1.03 | -16.92 | 43.16 | Lower highs and lows | 33 / 12 |
| NVDA | -6.45 | -6.07 | 89.20 | 3.11 | -1.77 | -27.77 | 46.08 | Lower highs and lows | 30 / 7 |

NVDA volatility includes a 31.48% close-to-close move on Nov 23 ($125.53 to
$165.05). The observation was retained as received. Its cause and accuracy
remain unverified against another source.

Verified the prior bar one second before Dec 18 close. On Nov 27 at 17:59
UTC the last session was Nov 25. At 18:00 UTC it was Nov 27. At both early
close boundaries and Dec 18 close, independent Wilder RSI matched technical
reports and screens for all three companies. Strict five-bar extrema matched
pivot dates and two-session confirmation delays over the 120-session window.
Pattern candidates and confirmations respected cutoffs. These checks concern
date eligibility, not predictive validity or original publication vintages.

Chromium restricted to loopback verified overview prices, technical candles,
SMA50 and RSI, the risk table and screening. Default RSI below 30 returned
none. RSI at least 45 returned AAPL and NVDA. Missing revenue stayed unavailable.
The checks passed again after a clean cluster and dashboard restart with the
persistent Python environment. No further provider calls, browser exceptions
or new confirmed defects. Prior 80 preflight regressions stand, with no code
changes requiring another run. Original backtests and UI were unchanged.

### Reuse the stored observations

From the repository root in the same WSL account, use a fresh shell. If
http://127.0.0.1:18093/dashboard already works, reuse it. Otherwise run

```bash
source "$HOME/.local/share/market-observatory/pilot-20261218/stored.sh"
psql -XAtc 'show transaction_read_only; select count(*) from stock_prices'
python -m uvicorn backend.main:app --host 127.0.0.1 --port 18093
```

Expect on and 2505 before any new market approval. The local helper starts
the existing cluster if stopped, checks the target, selects Python 3.13.18,
disables dotenv, news and LLMs, and sets read-only transactions and
DATA_MODE=demo to prevent live startup. Choose the real company symbols,
not the separate fictional DEMO fixture. Stop uvicorn with Ctrl+C and, when
no clients need it, use `pg_ctl -D "$ROOT/data" stop -m smart`.

Private WSL evidence under `$ROOT` includes init.json, initial.json,
baseline.json, repeat.json, browser.txt and restarted-browser.txt. The
custom-format market-verified.dump has a readable restore catalog and passed
`(cd "$ROOT" && sha256sum -c SHA256SUMS)`. A full restore was not tested.
Keep the directory private and intact. It is local to this WSL distribution.
If missing, stop and locate a verified backup before any recovery action.

For reference, the contents of stored.sh are

```bash
set -eu
umask 077
export ROOT="$HOME/.local/share/market-observatory/pilot-20261218"
export PATH="$ROOT/pg17/bin:$ROOT/venv/bin:$PATH"
unset DATABASE_URL PGSERVICE PGPASSWORD PGUSER
export PGHOST="$ROOT/socket" PGPORT=55491 PGDATABASE=market_pilot_20261218_recovery
export PILOT_DATABASE_URL="postgresql+psycopg2:///$PGDATABASE?host=$PGHOST&port=$PGPORT"
export XDG_CACHE_HOME="$ROOT/cache" PYTHON_DOTENV_DISABLED=1
pg_ctl -D "$ROOT/data" status >/dev/null || pg_ctl -D "$ROOT/data" -l "$ROOT/server.log" start
test "$(psql -XAtc "show data_directory")" = "$ROOT/data"
test "$(psql -XAtc 'select current_database()')" = "$PGDATABASE"
export DATABASE_URL="$PILOT_DATABASE_URL" PGOPTIONS='-c default_transaction_read_only=on'
export DATA_MODE=demo DEPLOYMENT_MODE=local NEWS_ENABLED=false PORTFOLIO_LLM_ENABLED=false
export RESEARCH_LLM_ENABLED=false RESEARCH_CHECKPOINTS_ENABLED=false
export GROQ_API_KEY='' TAVILY_API_KEY='' SEC_USER_AGENT=''
```

## Completed SEC structured facts pilot

December 18, 2026 Pacific, December 19 UTC. Both Yahoo passes and the one
SEC structured facts run are complete. **Do not run init, market, facts,
live API startup or another external request.** The next separate decision
is [the now completed SEC filing stage](live-provider-validation.md#completed-sec-filing-pilot).
No HTML, Yahoo, Groq, Tavily, RSS or Gmail traffic during the SEC stage.

### Restart and evidence

Reuse http://127.0.0.1:18093/dashboard if already running. Otherwise from
the repository root in Ubuntu WSL, run

```bash
source "$HOME/.local/share/market-observatory/pilot-20261218/stored.sh"
psql -XAtc 'select current_database(), current_setting($$transaction_read_only$$), (select count(*) from stock_prices), (select count(*) from financial_observations)'
python "$ROOT/local-dashboard.py"
```

The historical result was `market_pilot_20261218_recovery|on|2505|10102`. After the December 29 backfill expect `market_pilot_20261218_recovery|on|2505|10164`. Stop on mismatch.
The persistent local launcher runs backend.main:app on loopback using the
stored.sh environment above and rejects non-Unix socket connections through
a Python audit hook. Demo mode disables refresh. Select AAPL, MSFT or NVDA
for the stored observations. No private identity is needed for browsing.
Ctrl+C stops the foreground dashboard. The optional cluster stop command
is in the Yahoo section. Never reinitialize the original database.

The original database backup remains intact. The new owner-only
`$ROOT/market-sec-verified.dump` passed catalog inspection, a full data stream
read and SHA-256 validation. No full database restore was performed.
Verify both with

```bash
(cd "$ROOT" && sha256sum -c SHA256SUMS && sha256sum -c SHA256SUMS-SEC)
```

Private files include facts-first.json, sec-checks.json, sec-audit.log,
verify-facts.py, check-sec.cjs, sec-ui.log and embedding-check.json. The
contact stays in the private pilot directory outside the repository. Do
not print it, export this directory or use the identity for another request
without approval. Offline accounting checks can be repeated with
`PYTHONPATH=.:tests python "$ROOT/verify-facts.py"` from the repository
after sourcing stored.sh. The checker verifies this specific snapshot.

### Transport, data quality and historical availability

Verified the private contact format, schema compatibility, Unix-socket
cluster, pilot marker, database identity, three active members, empty
portfolios, original backup checksum and every original market bar before
the run. One scripts.approved_pilot facts call at 05:29 UTC used seven
logical cold reads and seven physical attempts. The common SEC mapping
was fetched once and reused twice. Each company had one companyfacts and
one submissions request. Identity matched both payloads and the mapping.
No retries or cooldown. The persistent sec:2026-12-19 count went from 0 to
7 of 30 and stayed there through dashboard checks. The application retains
the last pace stamp. The 0.55 s spacing policy was checked with a controlled
clock, not measured per wire request. The dashboard did not trigger any
provider calls. All 2,505 OHLCV rows still match baseline.json. Keep the
NVDA November 23 price jump independently unverified.

| Issuer / CIK | Facts | Accessions | Annual / quarter / YTD / instant facts | Filing date range | Annual / TTM end | Standalone quarter end |
| --- | ---: | ---: | --- | --- | --- | --- |
| AAPL 0000320193 | 3,342 | 71 | 436 / 1,020 / 529 / 1,357 | 2009-07-22 to 2026-11-03 | 2026-09-26 | 2026-06-27 |
| MSFT 0000789019 | 3,691 | 69 | 439 / 1,292 / 572 / 1,388 | 2009-10-23 to 2026-10-28 | 2026-06-30 | 2026-09-30 |
| NVDA 0001045810 | 3,069 | 70 | 372 / 978 / 538 / 1,181 | 2009-08-20 to 2026-12-09 | 2026-01-25 | 2026-10-25 |

These are standardized observations across versions. Coverage varies by
tag and date. All 10,102 normalized rows matched cached SEC facts by
taxonomy, tag, unit, period, value, accession, form and filing date. Verified
source URLs, filing linkage, availability and retrieval order. Retrieval
records the refresh start. Units were USD, USD/shares and shares. No duplicate
keys or conflicting same-version values. Replaying all three stored batches
twice in a separate in-memory SQLite database preserved 210 accessions
and 10,102 observations.

AAPL had 37 observations from a 10-K/A and MSFT 54 from a 10-Q/A. NVDA had
none from amendments. Validated version selection at each availability
boundary for 69, 72 and 90 changed tag/unit/period groups respectively.
These include comparative revisions and per-share changes. Differences
alone do not establish accounting errors or formal restatements.
Examples include MSFT June 2017 assets of $241.086B subsequently reported
as $250.312B and NVDA April 2024 diluted EPS of $5.98 later reported as
$0.60. Checked all three latest reports one second before and at acceptance.

Exact acceptance used for 2,219 AAPL, 1,118 MSFT and 927 NVDA facts.
Other facts used the next New York midnight after filing. This includes
99 NVDA facts where the recorded acceptance preceded the Monday filing by
more than one calendar day (0001045810-21-000163 and 0001045810-23-000175).
The filing rows retain the exact times. This conservative delay prevents
earlier use. No archived submissions or HTML were fetched. Availability is
a reconstruction from filings and does not establish historical first-seen
times, SEC dissemination time or full rendered statement reconciliation.

### Accounting and valuation checks

Independently selected values from stored rows for the nine issuer/period
combinations. Checked income, expenses where supported, diluted EPS,
assets = liabilities + equity, cash, debt components, shares, CFO, capex,
FCF, comparable revenue and net income growth, gross/operating/net margins,
ROE and ROA using opening and ending balances, liquidity and leverage.
Verified missing interest coverage and market multiples. Annual amounts
below are USD billions except per-share EPS and percentages.

| Issuer | Revenue | Gross profit | Operating income | Net income | EPS | CFO | Capex | CFO less capex | Revenue YoY | Net margin |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AAPL | 478.834 | 233.602 | 158.063 | 132.175 | 8.98 | 145.097 | 9.041 | 136.056 | 15.06% | 27.60% |
| MSFT | 331.839 | 225.465 | 155.237 | 133.749 | 17.95 | 182.935 | 115.948 | 66.987 | 17.79% | 40.31% |
| NVDA | 215.938 | 153.463 | 130.387 | 120.067 | 4.90 | 102.718 | unavailable | unavailable | 65.47% | 55.60% |

| Issuer | Assets | Liabilities | Equity | Cash | Total debt | Period-end shares, billions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| AAPL | 404.548 | 292.455 | 112.093 | 36.305 | unavailable | 14.532259 |
| MSFT | 758.376 | 315.989 | 442.387 | 20.935 | unavailable | 7.427 |
| NVDA | 206.803 | 49.510 | 157.293 | 10.605 | 8.468 | 24.304 |

- All three TTM selections use the latest supported full fiscal year.
  MSFT and NVDA have newer quarters without complete compatible four-quarter
  chains. AAPL has no separate latest Q4 flow set. TTM EPS remains unavailable.
  Periods differ across companies. Never describe these as aligned December TTM.
- Standalone quarter revenue was $109.417B, $92.279B and $115.844B respectively.
  MSFT Q1 CFO of $58B less $39.367B capex gave $18.633B. The other latest
  quarters lack compatible standalone cash flows. Do not subtract cumulative
  amounts across filings. NVDA PaymentsToAcquireProductiveAssets is broader
  than the PP&E concept. No proxy substituted. AAPL and MSFT lack DebtCurrent.
  Current maturities alone do not establish total current debt. None has the
  mapped InterestExpense for these periods.
- For every period, valuation candidates matched statement amounts, IDs,
  dates and sources. CFO less capex remains distinct from FCFF and FCFE.
  The existing hypothetical test fixture with NVDA's annual share count
  reproduced fixture equity divided by those shares. The browser also
  reproduced the built-in example. Neither is an issuer valuation. No forecast,
  WACC or other issuer-specific assumption was supplied or inferred.
- December 18 stored closes are reference observations only. No synchronized
  current price/share snapshot exists. Market capitalization, EV, P/E, P/S,
  P/B, price/FCF, EV/revenue, EV/EBITDA, earnings and FCF yields remain
  unavailable. No dated estimates for forward P/E or PEG, no verified dividend
  rate for yield, and no operating tax allocation for ROIC.

### Defects, verification and next stage

The pilot previously continued on failures and had no resource-level facts
audit. It now checks the bounded URLs and issuer identities, records dispatches
and stops on failure. Added the missing direct Liabilities mapping and balance
sheet line. Corrected missing valuation input classifications and stale
candidate displays after filter changes. The valuation table shows amounts,
dates and accessions with complete evidence retained. Sparse chart values
previously disappeared as isolated SVG moves. Markers now preserve gaps.
Verified two isolated AAPL quarterly FCF points.

Chromium restricted to loopback verified all three overview summaries,
nine statement selections including all three statement groups, charts,
sources, valuation candidates, example DCF and company comparison with
different reporting dates. TTM revenue growth >=16% matched MSFT and NVDA.
Adding RSI14 >=45 left NVDA. No browser exceptions, external browser
requests or rejected outbound Python connections.

Focused offline pytest on tests/test_fundamentals.py, tests/test_pilot_guards.py,
tests/test_valuation.py and tests/test_screening.py passed 96 tests in 28.57 s
with one upstream Starlette warning. Both updated browser regression scripts
passed on a separate SQLite demo. An initial fixture without prices lacked
the AAPL selector. Loading the bundled read-only CSV into the temporary
test database resolved that setup problem. No original fixtures changed.

A persistent separate filing-venv and bge directory were prepared offline
from cached dependencies and verified local assets. The pinned BAAI/bge-small-en-v1.5
CPU test passed with 16 synthetic documents, 384 dimensions and eight
tokenizer chunk checks. pgvector 0.8.2 is available but disabled. Neither
sec_corpus nor financial_rag is installed. No index or HTML corpus was
created. After separate approval follow the matrix, verify accessions before
download and keep the dashboard read-only. For an offline model check only

```bash
source "$HOME/.local/share/market-observatory/pilot-20261218/stored.sh"
"$ROOT/filing-venv/bin/python" -m scripts.check_filing_embeddings --directory "$ROOT/bge"
```

## Completed SEC filing pilot

December 19, 2026. This entry supersedes earlier proposed filing setup,
temporary paths and dashboard commands. **Do not fetch the filings again,
initialize schemas, regenerate embeddings or start the live API.** The
Yahoo, structured SEC and HTML approvals have all been spent. Recovery
used only local artifacts, PostgreSQL and loopback. No external calls.

### Restart the populated read-only dashboard

Reuse [Market Observatory](http://127.0.0.1:18093/dashboard) if running.
Otherwise run these commands from the repository root in Ubuntu WSL as
nthuang. The persistent helper starts the existing PostgreSQL 17 cluster
if necessary and verifies the database, read-only mode and corrected
snapshot before launch.

```bash
source "$HOME/.local/share/market-observatory/pilot-20261218/filing-stored.sh"
python "$ROOT/local-dashboard.py"
```

The launcher uses the private peer-only socket on port 55491,
market_pilot_20261218_recovery, filing-venv, local bge assets,
sec_corpus_v3, financial_rag_v3 and DATA_MODE=stored. It disables dotenv
and blocks non-Unix outbound connections. The health banner can label
non-live data as demo and counts 1,503 equity prices separately from
1,002 benchmark rows. The filing adapter reads the real PostgreSQL corpus.

For this page session, in a second Ubuntu shell copy the local key without
displaying it. Paste into Settings → Private access → Private research key,
clear the clipboard, then open Financial Filings → Explore filings.

```bash
clip.exe < "$HOME/.local/share/market-observatory/pilot-20261218/research-key.private"
```

Keep the key, SEC identity, WSL helpers, raw artifacts and dumps private.
Stop the dashboard with Ctrl+C. If the cluster is also unneeded and clients
have disconnected, use `pg_ctl -D "$ROOT/data" stop -m smart` in the
sourced shell. A cluster stop/start and a Windows loopback check passed.

### Recovery and verification

No ingestion, embedding, evaluation or pytest jobs were still active.
Only the old dashboard needed replacement. The persistent database retained
2,505 market rows, 10,102 SEC facts and 210 filing accessions. The original
six documents and historical extraction remain intact. The
[approved filings](live-provider-validation.md#completed-sec-filing-pilot)
used six logical reads and six HTTP attempts (shared UTC SEC ledger 7 → 13
of 30), without new metadata reads or duplicate downloads.

The corrected extraction, local ONNX embedding, exact pgvector and keyword
indexing, repeat check, 30 questions and 90 retrieval runs had already
finished. Verified 6 corrected documents, 106 sections, 930 chunks,
930 keyword entries, 930 vectors and 930 active members. See the
[per-filing audit, measurements and snapshot identities](financial-rag.md#stored-sec-pilot-verified-december-19-2026).
Keep sections-v3.json, index-initial.log, index-repeat.log, questions.txt,
query-results.json and query-eval.log in the private pilot directory.

All 405 returned ranks passed independent company, cutoff, form, section
and excerpt checks. Three pre-acceptance prompts had no evidence per
strategy. Wrong-company and unanswerable prompts can still retrieve related
text. Do not treat a result as support for the requested assertion.
Open the [independent review packet](review-packets/sec-real-v1.html)
and export decisions privately. The blank export, narrow viewport and
offline behavior passed Chromium checks. No human judgments or quality
metrics have been added. Keep the [rank manifest](../data/evaluation/sec-real-v1.json)
separate from the fictional benchmark.

Two additional defects were reproduced during recovery and fixed in
backend/filings/service.py. The MSFT quarterly sections endpoint hit a
three-second timeout and returned 503 because it hashed the entire source
per chunk. It now bounds eligible rows and validates each source once
within the same SQL snapshot. A long first filing could also exhaust
the 24,000-character comparison allowance. Interleaving preserves excerpts
from both sides. Tests in tests/test_filing_recovery.py cover tamper
rejection and two-sided output. Parser fixes and remaining limitations
are recorded in the per-filing audit.

- On the separate restored copy, check-agent.py routed the AAPL supply-chain
  question to Fundamental and Risk. The scoped LangChain filing_search
  returned five exact annual excerpts with stable evidence IDs. The
  LangGraph run interrupted after cache_lookup, released connections and
  recovered twice with its original cutoff and pinned corpus. Cache identity
  was stable on repeat and changed with cutoff or snapshot. No provider
  cache hit was tested. At July 31 10:01:01 UTC no AAPL filing was eligible.
  Validation rejected a different issuer, a fabricated forecast and an
  unsupported profitability claim. The result was deterministic and partial,
  with no model or news calls and no inferred DCF assumptions.
- Chromium check-rag.cjs passed all six filings across three issuers.
  Verified filing dates, report periods, SEC link targets without opening
  them, Business on both annual reports, Risk Factors and MD&A throughout,
  five hybrid results per issuer, exact passage inspection, both NVDA
  comparison sources, the November 1 cutoff (August only), research transfer
  and qualitative valuation context. No browser errors or external requests.
  See rag-ui.log and rag-dashboard.log.
- Recovered filing-focused.log with 38 passed, 0 failed, 0 skipped in
  33.65 s and filing-full.log with 544 passed, 0 failed, 0 skipped in
  347.70 s including the earlier 528-test baseline. Both precede the two
  recovery fixes. The synthetic filing browser harness passed. The original
  backtest reproduced 123 sessions, 85 trades, −0.6962% return and −0.2165
  Sharpe (backtest-filing.json). Original fixtures unchanged.
- After both fixes, `python -m pytest -q tests/test_filing*.py` on separate
  market_filing_tests passed 80, failed 0, skipped 0 in 37.71 s
  (recovery-tests.log). One upstream Starlette warning in the full and
  affected runs. Counts overlap. No new full run or hosted CI claim.

### Private recovery points and next action

All four backup checksums passed. Preserve market-verified.dump,
market-sec-verified.dump and pre-filings.dump. The pre-schema restore
used market_pilot_pre_filing_restore. The completed post-index backup
`$ROOT/market-filings-verified.dump` has SHA-256
`3b9a34f378adaf3a5543ff62f184063048f3bb0cab6f332da8fb182c1a9b71e2`.
Its separate restore market_filing_post_restore matched counts, source
hashes, vectors and active snapshot. The checkpoint test used that copy.
Keep recovery testing off the persistent pilot. To recheck the dump after
sourcing the helper, run

```bash
(cd "$ROOT" && sha256sum -c SHA256SUMS-FILINGS)
```

Next, review the packet and the [bounded Yahoo snapshot proposal and
separate NVDA verification plan](live-provider-validation.md#completed-yahoo-current-snapshots).
No further provider traffic is authorized. Test physical transport limits
offline before any approved snapshot run. Groq, Tavily, Yahoo RSS and
Gmail remain pending separately.

## Completed Yahoo snapshot pilot

December 19, 2026. This entry supersedes earlier pending snapshot proposals.
**Authorization spent. Do not rerun the snapshots stage or any earlier
ingestion.** Quotes expire individually on December 20 around 16:06:33 UTC.
After expiry the current multiples intentionally become unavailable. The
private checks and audit preserve the observed results. Do not change the
clock, extend TTLs or use a live startup to repopulate them.

### Restart and continue

Reuse [the dashboard](http://127.0.0.1:18093/dashboard) if running.
From the repository root in Ubuntu WSL as nthuang, when stopped run

```bash
source "$HOME/.local/share/market-observatory/pilot-20261218/filing-stored.sh"
python "$ROOT/local-dashboard.py"
```

The existing helper starts the dedicated cluster, checks read-only mode,
database and corpus, and loads local BGE and the private session key. For
protected research, use a second Ubuntu shell and run

```bash
clip.exe < "$HOME/.local/share/market-observatory/pilot-20261218/research-key.private"
```

Paste in Settings → Private access → Private research key and clear the
clipboard. No key is needed for the financial overview. Select the annual
period to see directly reported diluted EPS. Expand the financial ratios
and supporting sources to inspect dates, tags and provenance. The DCF
workspace keeps inputs hypothetical. No restart helper changes required.

### Scope, storage and observed results

Confirmed peer-only dedicated PostgreSQL on 55491, database
market_pilot_20261218_recovery, isolated pilot marker, watchlist, no
personal portfolios and the original active corpus. Before dispatch,
verified the four prior backups, created pre-snapshots.dump and passed
19 offline guard tests. The single-use scripts.approved_pilot snapshots
stage recorded 3 logical requests and 5 of 15 physical attempts, including
cookie bootstrap, crumb and three v7/finance/quote calls. No redirects,
retries, historical refresh, SEC or other providers. Persistent Yahoo
profile reservations reached 3 of 20. Shared SEC count stayed at 13.
See [transport accounting](live-provider-validation.md#completed-yahoo-current-snapshots).
Keep snapshots-v1.json and all generated checks private under $ROOT.

All three were NasdaqGS USD equities, market CLOSED, Yahoo delay field 15.
The December 18 regular-session prices match stored closes to cents. Quote
times below are UTC. Profiles were received December 19 at 16:06:32–33 UTC.
Each single response supplied sharesOutstanding, without an independent
share effective date. No weighted-average or period-end substitution.

| Ticker | Quote UTC | Price | Shares | Calculated cap USD | Yahoo cap USD | Fiscal year end | SEC accession |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| AAPL | 21:00:00 | 337.76 | 14,532,182,000 | 4,908,389,792,320 | 4,908,390,023,168 | 2026-09-26 | 0000320193-26-000026 |
| MSFT | 21:00:01 | 452.15 | 7,426,194,552 | 3,357,753,866,686.80 | 3,357,753,737,216 | 2026-06-30 | 0001193125-26-323660 |
| NVDA | 21:00:01 | 141.22 | 24,000,000,000 | 3,389,280,000,000 | 3,389,279,961,088 | 2026-01-25 | 0001045810-26-000021 |

| Fiscal-year valuation | P/E | P/S | P/B | Earnings yield | P/FCF | FCF yield | EV USD B | EV/EBITDA | EV/revenue |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AAPL | 37.14 | 10.25 | 43.79 | 2.69% | 36.08 | 2.77% | — | — | — |
| MSFT | 25.10 | 10.12 | 7.59 | 3.98% | 50.13 | 1.99% | — | — | — |
| NVDA | 28.23 | 15.70 | 21.55 | 3.54% | — | — | 3,387.143 | 25.42 | 15.69 |

Independent Decimal checks in snapshot-verify.py matched all 22 available
cells including capitalizations and confirmed the eight unavailable ones
against both the report and comparison. Tested historical exclusion at
December 18 23:00 UTC, even though the quote time preceded that cutoff.
Calculated cap differences from Yahoo were below 0.000005% in all cases.
In table order, Yahoo P/E was 36.59, 23.60 and 14.80 using Yahoo trailing
EPS 9.23, 19.16 and 9.54. Yahoo P/B was 43.79, 7.14 and 12.74 using
book values per share 7.713, 63.351 and 11.082. Both provider ratios
reproduced from price and provider per-share data. Their reporting spans
were unspecified. Other requested multiples were absent from the response.

The application uses same-period income, sales and equity from the SEC.
MSFT and NVDA have newer interim earnings but lack contiguous four-quarter
chains. The figures above use the latest supported full years. The UI and
direct answers show earnings basis and quote dates. See the
[accounting replay](fundamental-analysis.md#december-19-2026-stored-accounting-review)
and [valuation reconciliation](valuation.md#december-19-2026-snapshot-validation).
The nonoperating interest mapping was corrected and tested in memory.
The original 10,102 SEC records were preserved without a backfill.
No broader productive-asset, debt, cash flow or EPS substitutions.

### Verification and recovery

- snapshot-ui.cjs passed all three overviews, nine statement selections,
  observed valuation references, blank assumptions, the unchanged DCF
  example and comparison across differing period ends. P/E below 30
  matched MSFT and NVDA. Adding RSI14 at least 45 left NVDA. No browser
  errors, external browser traffic or blocked server connections.
- snapshot-agent.py verified current and historical Fundamental Agent tools
  for all three issuers. Scoped deterministic partial runs reported zero
  model and news calls. Simple metric questions also took the direct route
  and matched P/E, price times and fiscal-year labels. Neither path used
  live interpretation.
- Isolated market_filing_tests with pgvector 0.8.2. Focused suite 114
  passed, 0 failed, 0 skipped in 23.55 s. Final full pytest 564 passed,
  0 failed, 0 skipped in 90.27 s after the direct answer update. One
  upstream Starlette warning. See snapshot-focused.log and
  snapshot-final-full.log. Synthetic fundamental, valuation/comparison,
  screening and research Chromium harnesses passed. The original backtest
  matched the committed results and prior reproduction exactly, 123 sessions,
  85 trades, −0.6962% return and −0.2165 Sharpe. Hosted CI unverified.
- All six private dump checksums verified. pre-snapshots.dump SHA-256
  `6ae72884181455077ca48294bc86f7747fe56190749ff467fe3c2c9ee10a2132`.
  market-snapshots-verified.dump SHA-256
  `0d7fd435a09036b9a97a3ef8058f8e676bca5cd6a70a11e3851ef0e884d7ae82`.
  Separate market_snapshot_post_restore matched cache payloads, budgets,
  2,505 market observations, 10,102 SEC observations, 210 accessions,
  6 documents, 106 sections, 930 chunks and 930 vectors including a
  vector content digest. Active corpus remained
  `a78184f610a9659fb370805a3590089e5e494ef41170009f0e107341a18aaed9`.
  Independent valuation checks also passed on the restored copy.
  Verify checksums from the sourced shell with
  `(cd "$ROOT" && sha256sum -c SHA256SUMS-PRE-SNAPSHOTS && sha256sum -c SHA256SUMS-SNAPSHOTS)`.

Next, prepare offline physical dispatch guards and the cache-only repeat for
[news and sentiment](live-provider-validation.md#completed-news-and-sentiment-pilot).
The pinned sentiment model assets need separate provisioning. The
[independent NVDA check](live-provider-validation.md#separate-nvda-observation-check)
is also pending separate approval. No provider traffic is authorized.

## Completed news and sentiment pilot

December 19, 2026. This supersedes earlier news preflight and missing-model
notes. **Both news authorizations have been consumed. Do not repeat
Tavily, RSS, history, quotes or SEC work.** No model download was needed.
No Groq, SEC, article, Yahoo quote, Gmail or Tiingo requests occurred.
Preserve the shared persistent WSL directory and database.

### Read-only access

Reuse [Market Observatory](http://127.0.0.1:18093/dashboard) if running.
Otherwise, from the repository root in Ubuntu WSL as nthuang, run

```bash
source "$HOME/.local/share/market-observatory/pilot-20261218/filing-stored.sh"
python "$ROOT/local-dashboard.py"
```

The helper starts the existing peer-only PostgreSQL cluster on 55491,
checks market_pilot_20261218_recovery, read-only mode and the pinned
filing corpus, and now sets SENTIMENT_MODEL_DIRECTORY to $ROOT/sentiment.
The local launcher blocks outbound connections. Do not start the live API.
In a second Ubuntu shell copy the local research key without displaying it

```bash
clip.exe < "$HOME/.local/share/market-observatory/pilot-20261218/research-key.private"
```

Paste in Settings → Private access → Private research key, then clear the
clipboard. Choose a company, open News & Sentiment and expand the dates,
distribution or individual source when needed. To revisit this exact period
after the default window rolls forward, set start to December 1, 2026
00:00 UTC and cutoff to December 19, 2026 16:24 UTC with strict mode on.

### Ingestion and evidence

Original market, SEC, filing and snapshot identities matched. Required
news tables existed and were empty. No migration or initialization was
needed. The credential check exposed no key. The approved runner now uses
fixed, metered HTTPS dispatches with no retries or redirects, distinct
durable logical and physical reservations and a fail-closed cache repeat.
The RSS parser now records yahoo_rss on standalone feed items, correcting
the previous unknown provider fallback. See the [approval ledger](live-provider-validation.md#completed-news-and-sentiment-pilot).

| Provider | Logical | HTTP | Received | Rejected | Eligible | Beyond display cap | Stored | Duplicates skipped |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tavily | 3 | 3 | 16 | 6 | 10 | 4 | 6 | 0 |
| Yahoo RSS | 3 | 3 | 48 | 27 | 21 | 0 | 21 | 0 |

All requests returned 200. Tavily exclusions were two non-articles,
one unrelated item, one outside the session and two after close. The
five-result display limit omitted four otherwise eligible Microsoft hits.
RSS filtered 27 unrelated items. Stored AAPL/MSFT/NVDA rows were 1/5/0
from Tavily plus 8/6/7 from RSS. The AAPL repeat reused one article
with unchanged retrieval time and no added dispatches or budget changes.
Yahoo snapshots stayed at 3 logical and 5 HTTP. SEC stayed at 13.
Keep news-tavily-v1.json and news-rss-v1.json private.

All four pinned model files were recovered from the stopped optional-model
container. [Model identity, dates, classifications and limitations](financial-sentiment.md#real-news-pilot-december-19-2026)
are recorded separately. The 27 company observations across 25 canonical
URLs and 10 publisher hosts produced 10 positive, 12 neutral, 5 negative
and zero abstained labels. The second pass inserted zero rows. No production
accuracy or company-specific implications are established.

Open the local Git-ignored `docs/review-packets/news-real-v1.private.html`
or its private copy at `$ROOT/news-real-v1.private.html`. All 27 items
have blank human labels, optional relevance and notes, and collapsed
predictions. Export before closing. The offline generator is
`$ROOT/news-packet.py`. Preserve the independent fictional packet.
Never commit the private review or raw excerpts.

### Integration and verification

The dashboard previously used the last price date as its cutoff, hiding
weekend observations. Stored mode now defaults to the current UTC minute
and shows the most recent published headline on Overview. News cards show
excerpt previews, source hosts, dates and optional exact inputs. The default
stored news tool had returned unavailable when providers were disabled.
In stored mode, financial_news now retrieves up to five recent deduplicated
items per approved issuer over 30 days with strict observation cutoffs.
The sentiment tool still enforces separate classification cutoffs.

- news-audit.py verified content, identities, source URL normalization,
  company matching, publication times, classification linkage, scores,
  repeatability, rolling math, null coverage and both provider journals.
- news-agent.py verified scoped LangChain sources, evidence IDs, URLs,
  sentiment evidence, stable same-cutoff cache keys, cutoff changes,
  historical exclusion, invalid issuer and forecast rejection and combined
  fundamental/news workflow. Deterministic partial results with no model
  or news calls. No live research-report cache hit was claimed.
- news-ui.cjs passed the private packet mobile/blank export checks,
  all 27 real cards and link targets without opening them, latest headlines,
  distributions, history, strict missing coverage and research transfer.
  news-stale.cjs checked the stale warning using an isolated browser response
  limited to older stored items. No outbound browser or server requests.
- 12 offline guard checks before dispatch. A subsequent agent test exposed
  an isolated SQLite fixture using different in-memory databases across
  threads. Sharing that fixture via StaticPool corrected the test. Final
  focused suite 167 passed, 0 failed, 0 skipped in 20.93 s. Full suite
  576 passed, 0 failed, 0 skipped in 103.34 s on market_filing_tests
  including durable provider-crash recovery. One upstream Starlette warning.
  Counts overlap. Synthetic sentiment, research, technical and public
  Chromium harnesses passed. Original backtest output unchanged, 123 sessions,
  85 trades, −0.6962% return and −0.2165 Sharpe. No hosted CI claim.
- All eight private dump checksums passed. pre-news.dump SHA-256
  `13b96258715079933a556e85b80000429c4ef72d2ef89971627bc312f77f4919`.
  market-news-verified.dump SHA-256
  `46553f4fe49f47b9c9ae7af7ebf77f0709da4a37fd962f23f087d611dd7e3b36`.
  Restored separately into market_news_post_restore. Verified matching
  counts, observation and classification digests, journal/cache payloads,
  budgets and independent audit. Preserved 2,505 prices, 10,102 SEC facts,
  210 accessions, six documents, 106 sections, 930 chunks and vectors,
  the existing active corpus ID and all three valuation snapshots.
  Run `(cd "$ROOT" && sha256sum -c SHA256SUMS-PRE-NEWS && sha256sum -c SHA256SUMS-NEWS)`
  after sourcing the helper to verify the new files.

### Pending work requiring separate scope

1. Review the private packet independently. The [Groq checkpoint](#groq-verification) supersedes the earlier proposal.
2. Consider a separate dated last-known snapshot display after expiry.
   Show quote time, share context, retrieval time and expiry prominently.
   Keep expired fields out of current ratios, screening and historical
   valuation. Use Nasdaq sessions, weekends, holidays and early closes to
   explain age separately from cache TTL. Test each transition.
3. Reconcile missing fiscal fourth quarters against same-accession evidence
   and require contiguous, compatible spans, units, versions and cutoffs
   before rolling four quarters. Keep fiscal-year labels until supported.
   Seek complete debt components and PP&E-only cash payments without
   substituting partial debt, intangibles or accumulated depreciation.
4. For a separately approved cached interest backfill, dry-run on a new
   restore first. Require all original observation IDs to remain, diff
   only the verified interest tags, check accession, units, sign, period,
   cutoff and SIC exclusions, then validate idempotent inserts and replay
   coverage ratios. Back up before any persistent write. No SEC network
   access is required for that proposed replay.
5. The November 23 NVDA observation remains unchanged and independently
   unverified. No Tiingo credential was found in the checked Windows/WSL
   settings or project environment file. The [separate Tiingo proposal](live-provider-validation.md#separate-nvda-observation-check)
   remains pending. No further external requests are authorized.
