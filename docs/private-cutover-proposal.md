# Private stock-review cutover proposal

**Superseded for local use.** The [new private stored-only application](../deploy/private/README.md) is running separately. No live providers or schedules were enabled. Independent custody and host isolation are optional recovery measures for this personal deployment.

December 29, 2026 Pacific. Planning only. The [private rehearsal record](research-development-handoff.md#private-rehearsal-status) describes what ran. The existing stock-review volumes and the recovery pilot remain separate. Never use the ordinary Compose startup sequence for this work. Its dependencies include migration and live ingestion.

## Controlled preflight results

December 30 update. [Current offline inventory, administrator procedure and custody supplement](private-infrastructure-preflight.md) supersede the historical findings below. Docker startup is on hold by owner instruction. Bind path identity is resolved offline. The recorded ingest index is absent from the cold store. The vector image carries PostgreSQL 17.10. A compatible target image and the replacement API still need release pins.

The authorized preflight stopped before Docker startup. Active Windows profiles and Hyper-V defaulted to outbound allow, Ubuntu had a default route and this session lacked administrative rights to enforce host policy. No verified deny boundary covered Desktop, WSL and container forwarding. The private network namespace used for PostgreSQL tests does not constrain Desktop. Do not rely on DNS failure or an application flag for isolation. Require administrator-supervised egress controls covering IPv4, IPv6, DNS, proxies and forwarding, or an offline host with all uplinks disconnected. Verify effective policy and routes before startup and again inside an isolated test network before attaching workloads. Restore host policy only after verifying shutdown. Do not contact providers to test isolation.

Offline verification against the frozen capture found all four stock-review container and host configurations identical with restart policy no. PostgreSQL, API, n8n and the PG17 vector image each had a verified local amd64 manifest, config and layers. Original ingest content remains unverified. The workflow mount points to a hashed alias whose host source is unresolved. The current repository template cannot stand in for the original. All 1,330 PG entries and 10 n8n entries matched including data, modes, numeric ownership and modification times. Four embedding and four sentiment assets matched pinned sizes and digests. No evidence of new source activity. Engine events, writable layers, actual network state, binding origin and reclaimable bytes remain unverified. Recheck using restricted Engine queries only after isolation. Preserve originals and hold off on pruning.

### Portable recovery and custody

The following are **manual owner steps**. The portable package is encrypted. The independent random unlock file remains DPAPI-protected while staged locally. Until exported it still depends on the original Windows account. No material was uploaded. A network-isolated Linux process with a clean environment authenticated the portable package, test archive, six recovery archives and separate n8n config using the unlock bytes over an anonymous pipe. This tested independent decryption, not off-device retention.

1. Provide two trusted encrypted storage locations under separate custody. Verify the removable volumes and their actual mount points locally. Keep the unlock file separate from the archive set. Never paste file contents into chat or a terminal, or use a synced folder. Ensure the account that created the backups can still sign in.
2. In Ubuntu set the paths below. On the first device copy only portable.py, portable.gcm, portable-test.gcm, postgres.gcm, n8n.gcm, config.gcm, source17.gcm, roles17.gcm, upgraded17.gcm and the corresponding .sha256 sidecars from B. Keep portable.py alongside the archives. Verify each sidecar and independently check the reader digest below. Do not copy the runtime or working database directories.
3. With the second encrypted device mounted, replace the example destination with a verified new path on that device. The export tool checks that the path is outside /mnt/c and does not exist. It cannot certify physical separation or encryption. Run only after verifying both. It writes an opaque binary file and tests it without displaying it.

```bash
export B="$HOME/.local/share/market-observatory/private-20261229"
export K="$HOME/.local/state/market-observatory/keys-20261229"
umask 077
ulimit -c 0
/usr/bin/python3 -B "$B/export-key.py" /mnt/e/observatory-recovery.bin
```

4. On a different offline Linux device with Python 3 and cryptography already installed, mount both devices temporarily and run `python3 -IB /archive/portable.py /keys/observatory-recovery.bin` with the actual paths. Expect “Authenticated all recovery materials.” Then unmount and separate both devices. An approved password manager supporting secure file attachments can hold the unlock file instead under the owner's control. Keep its own account recovery independent. Record test date, custodian and success only. No off-device verification is claimed yet.
5. For approved disaster recovery, the reader also accepts two final arguments, the artifact name without .gcm and a new destination on restricted encrypted storage. Use n8n-config.tar.gz for the separately stored n8n config. Restored files contain sensitive plaintext. Preserve the original archives and protect the recovered files throughout.

Portable reader SHA-256 `4706f0e952e9afd6e5901d5f740c175c87885e1039967f5107d8788af062d15f`. Portable envelope SHA-256 `c68352c51030a90821e733f48cbf94efd6640bed3c982437f5eccb4f4a4d241e`.

### Baseline preparation package

Use `python -m scripts.prepare_private_baseline` only on a newly restored and separately approved target. Supply BASELINE_TARGET_URL via a protected environment and independently pin --database, --system-id and --database-oid from the reviewed target inventory. The operator must be able to inspect pg_control_system. Do not derive the expected identity from an unchecked connection. Verify source counts, owner, ACL and sequence fingerprints first. Require frozen writers and a maintenance window. No production invocation has occurred.

The command accepts PG17 and the observed six-table catalog or the exact eight-table unversioned result. It rejects other schemas, extensions beyond plpgsql, public functions, enabled event triggers and unsupported catalog definitions. It takes the migration advisory lock and exclusive table locks, checks frozen definitions and catalog fingerprints, then creates only watchlist and price_history_state in one transaction. A second call before versioned migration is a no-op. After ledger creation use the standard migration command instead. Unexpected drift requires a new review. Run the subsequent migrations before releasing the writer freeze. The preparation and downstream CLIs commit separately.

Focused tests require BASELINE_TEST_URL pointing to a fresh isolated six-table restore named baseline_preflight. Run `python -m pytest tests/test_private_baseline.py`. Do not reuse the already upgraded test database.

## Decisions still required

1. **Complete infrastructure preflight.** Keep Docker stopped. Require renewed startup authorization and verified containment first. Complete the [off-device custody checks](private-infrastructure-preflight.md#owner-custody-steps). Downloads require separate approval.
2. **Private cutover only.** After preflight, explicitly authorize a fresh frozen backup, a new private PG17.12-compatible target with pgvector 0.8.2, the reviewed six-table preparation and migrations below, the pinned updated API image and switching only the private API connection in stored mode. Specify the approved target and image digests, expected source fingerprint, credentials mechanism, exact host binding, rollback owner and window. Keep writes gated until acceptance. Preserve both source volumes, original images and configuration. Exclude pilot import, n8n startup or changes, public deployment, live data, background jobs, mail and cleanup. No general authorization to edit the private .env.
3. **Isolated equity rehearsal completed.** Follow the [production checklist](#production-readiness-checklist) and [next approval](#exact-next-approval) before any cutover.

## Cutover sequence

1. Freeze every writer, verify the two named volumes and check host headroom. Keep at least the estimated 10–15 GiB of working space plus a 20 GiB planning margin. Recheck cumulative storage for image exports, backups, WAL and test copies. Make a fresh encrypted PostgreSQL and n8n capture and independently test key recovery. Retain the previous evidence. Stop on drift, unverified backups or uncertain key custody.
2. Recover a copy and inventory it again. Compare all six original tables, sequences, ownership, grants, collation, extension state and application identities. A new table, schema drift, role change or unexplained count difference invalidates the observed preparation. Use the private source as the base. Restore into new storage with restricted networking and a dedicated runtime role. The rehearsal used a local administrative role and a private Unix socket. Production requires reviewed grants and authentication.
3. Run the [packaged baseline preparation](#baseline-preparation-package) before application revisions 1–4. Recheck the original six objects and sequence before and after each phase. Do not use the private rehearsal script, stamp an unknown schema, seed examples or infer watchlist preferences. Verify the five-symbol fallback with the owner.
4. Install compatible vector binaries in the target image, verify vector 0.8.2 in public, and confirm cosine distance. Verify research_graph through checkpoint revision 2, sec_corpus revision 1 and financial_rag revision 2. Checkpoint setup has distinct commit boundaries. On failure quarantine that candidate and rebuild from the verified backup. Repeat setup and confirm no data changes.
5. Confirm all original rows and sequences, budgets, delivery history, private permissions and read-only reports. Verify stale pricing, five technical series, empty structured data states and refusal of public-demo access. Run fixture tests separately for FIFO, authorization and checkpoint resume. Recheck the upgraded dump on a different restore. Keep the original unchanged. Switch only the approved API to the new database. Verify loopback reachability, no external traffic and rejection of unauthorized actions before approving any normal writes. Preserve post-switch changes for rollback.
6. Keep n8n inactive. The reviewed inactive template uses separate research and notification key references and no embedded credentials. The two secrets must differ and match their respective API settings. Confirm recipient, credential reference, timezone, stale-session rejection and duplicate suppression in a later isolated workflow review. Do not import, connect Gmail, test delivery or enable schedules under cutover approval.

## Reconciliation review

The comparison used the restored pilot_compare and the verified upgraded_check database. No real records were merged. The private archive upgraded17.gcm matched SHA-256 `ef5be2e060e91a75e0898c369aba7d3993ae7c85d863b18dd6e1180e86bf598c`. Its restored 17.12 logical fingerprint remained `5b2ef36d787eb1254e8e8c4cb9f5bdde316a8ff5c90fac5c6802c58620268619`. Pilot after.dump matched `d100edab38472650af390781b77c40e20f32d643e8f07b72d209cadff1d3a7cf`. The original decoded 17.10 export matched `dda1d6c57455284771a9e1a7a0226f0f4b9ee0e9db8e52db313e49a1fe853a83`. All pilot COPY rows and sequence values matched its isolated restore with local ownership. The normalized 17.12 replica fingerprint stayed `ba5fa55a0b2ba590fc173994999b30b0d2ac74e53bcd58f85147be031da7713c`.

### Market decisions

The comparison key was ticker and stored session date. Identical OHLCV does not establish identical revision or availability. Of 759 overlaps, 387 private observations were earlier than the pilot and 372 had no time. Another 248 missing times occurred outside the overlap. No pilot timestamp replaces a private value or gap.

| Ticker | Equal OHLCV | Different OHLCV | Pilot only |
| --- | ---: | ---: | ---: |
| AAPL | 216 | 37 | 248 |
| MSFT | 182 | 71 | 248 |
| NVDA | 167 | 86 | 248 |
| SPY and QQQ | 0 | 0 | 1,002 |
| Total | 565 | 194 | 1,746 |

Keep the 506 private-only AMZN and TSLA rows. Exclude the 565 duplicate price payloads. Of the 194 conflicts, 191 differ only at floating-point precision and three also differ in volume. The maximum absolute OHLC delta was 5.69 × 10⁻¹⁴ or less. None differed at cent precision. Never round or replace original values. All three volume discrepancies occurred on April 24, 2026. Retain private values pending independent exchange/session and corporate-action evidence.

| Symbol | Private volume | Pilot volume |
| --- | ---: | ---: |
| AAPL | 38,124,500 | 38,157,100 |
| MSFT | 27,413,900 | 27,457,400 |
| NVDA | 213,780,100 | 214,134,400 |

The encrypted manifest retains both exact OHLCV payloads and times per conflict. November 20 and 23 NVDA match across copies but the November 23 price remains independently unverified. Keep the warning on affected returns, risk and benchmark comparisons. The stored convention is Yahoo split-adjusted OHLC without dividend adjustment. Per-row corporate actions, exchange, currency and revision history cannot be independently established from the tables. Hold the 1,002 benchmark rows and 744 additional equity rows (636 earlier, 60 inside the private span, 48 later) until that review and a separate plan for derived indicators. No price IDs or precomputed signals transfer.

### Verified destination counts after isolated SEC phase

The 11 target tables began empty. Ordered columns matched. Each count is both the insertion count and final count.

| Dependency | Inserted rows |
| --- | ---: |
| Companies, filing accessions, structured facts | 3 / 210 / 10,164 |
| Documents, sections, chunks | 6 / 106 / 930 |
| Embedding model, embeddings, lexical entries | 1 / 930 / 930 |
| Corpus version, corpus memberships | 1 / 930 |
| Total | 14,211 |

No cross-database duplicates in these empty targets. The 210 accessions are distinct. All facts join their filings. No differing values were found for the same ticker, accession, tag, unit and period. Retain all 62 interest additions. Of 5,838 facts without an acceptance timestamp, 49 on 0001045810-21-000163 and 50 on 0001045810-23-000175 have a filing-level acceptance timestamp. Both NVDA filings match form and filed date. Preserve nulls and the later next-day availability, never infer earlier visibility. There are 117 filing records without acceptance times. Keep the unresolved NVDA financial roll warning.

Select only sec_corpus_v3 and financial_rag_v3 into the corresponding unversioned schema names. All six raw hashes match the legacy documents, but their parser text differs. Exclude the older 416 sections, 1,249 chunks and ingestion ledger. Verified raw, text and chunk hashes, matching content hashes for all 930 embeddings, 384 dimensions and complete model/corpus membership. Retain source timestamps and exact IDs.

Keep 1,265 prices, 645 timestamps, 19 news caches, two news usage entries, 30 research caches and one delivery. Three dated Yahoo snapshots remain archive-only. There are 27 distinct ticker/article identities and 25 distinct URLs and content hashes. Preserve cross-company attribution. The 27 sentiment input and identity hashes matched. No normalized private matches. Hold all news and classifications for rights, retention and model eligibility review. Destination normalized news, classifications and financial provider cache remain empty. There is no consent to transfer the private or pilot operational state.

Leave private budgets, logs, checkpoints, leases, ownership and credentials untouched. Keep providers disabled even on cache expiry. For future invalidation, namespace derived results by evidence and method version and retain the old records for audit. A cache miss cannot authorize dispatch. Before enabling any provider reconcile logical and physical reservations across both environments, account for consumed allowances by provider and window, quarantine ambiguous attempts, and deduplicate by original request identity. Never reset counters or infer fresh quota from the empty target tables.

### December 30 isolated execution

Verified both backups and authenticated sec-proposal.gcm with encrypted SHA-256 `b39fb58cb69f6991ee7f7c621199f9a987bd0f4060858e8d1f2525f92932d5bc` and stdin plaintext SHA-256 `0c168ce4ab46f2c11d0d704e54084286d55277876af32457cb37fb3c8c169b46`. scripts/reconcile_sandbox.py and scripts/reconciliation_evidence.py used read-only pilot_compare and a fresh upgraded17.gcm restore named reconcile_sandbox_20261230 (OID 58047, system 7711924258600210470). The dedicated name preserves the occupied synthetic sandbox.

The read-only dry run proposed 14,211 rows. A forced rollback after the full insert reproduced the migrated baseline fingerprint on a separate read. The serializable transaction then committed exactly 14,211 rows and explicit replay inserted zero. Added 3 financial companies, 210 accessions, 10,164 observations (62 interest expenses), 6 documents, 106 sections, 930 chunks, 1 embedding model, 930 embeddings, 930 lexical entries, 1 corpus version and 930 memberships.

All 35 table digests matched the approved result on both copies. The 24 unaffected tables retained all private records including 1,265 prices, 645 observation times, 620 gaps, caches, counters and delivery history. No pilot operational state transferred. Original PostgreSQL and n8n files including credential storage matched the frozen inventory. The recovery pilot stayed stopped. Both restored inputs retained their logical fingerprints. Foreign keys, pg_amcheck, raw document, text and chunk hashes and all 930 model-linked 384-dimensional corpus members passed. All 99 NVDA facts retained null acceptance times and their later availability cutoffs.

Offline Chromium passed overview, technical charts, desktop and mobile Fundamental Analysis with SEC citations and filing navigation. Annual / quarterly coverage was MSFT 50.88× / 52.78× and NVDA 503.42× / 194.29×. AAPL stayed unavailable. No current market snapshot, market cap or trailing P/E was supplied. All six filing section requests succeeded. AAPL hybrid search returned five passages from 40 lexical and 40 semantic candidates. Annual coverage ≥50 screened in MSFT and NVDA. Both MSFT Fundamental Agent tools succeeded with zero LLM or news calls. The deterministic fallback reported 40.31% and 36.15% margins with overall status `partial` because model analysis was disabled. Separate disposable regression cluster passed 93 focused tests and 629 full-suite tests with one upstream Starlette deprecation warning per run.

Encrypted backup `~/.local/share/market-observatory/private-20261229/sec-reconciled-20261230.gcm` (5,312,576 bytes) passed its SHA-256 sidecar `c7370ceb0de11fec971ae12dd10c4434c9820017818496d20f021e5d975e1874`. Independent restore into `sec_independent` on the second cluster matched normalized dump SHA-256 `e79e10e2e1f94eb71799c4b3be39b6725f69b099290f4dc465ebdaf551039d2d`. The earlier portable package excludes this backup and the proposal. Retain local key custody and both sidecars.

Both servers shut down cleanly with 38.2 GiB free on C:. Desktop isolation, ingest image identity, workflow binding and independent custody still block production.

### Offline market review

December 30, 2026. Reused the two stopped, isolated restores after checking archive hashes. Normalized pilot_compare and reconcile_sandbox_20261230 fingerprints matched before and after the review. Both servers shut down cleanly.

The read-only projection proposes **744 equity additions** (248 each AAPL, MSFT, NVDA). Preserve 1,265 original prices and 645 timestamps. Project 2,009 stock_prices and 1,389 stock_observations, with 620 unknown times and the other 33 tables unchanged. Exclude 565 identical OHLCV payloads, 191 precision differences and three April 24 volume conflicts. Hold 1,002 SPY/QQQ rows for missing listing and currency evidence. The 3,011-row scenario is diagnostic only. No actual market records were inserted or changed.

Encrypted proposal `~/.local/share/market-observatory/private-20261229/market-proposal-20261230.gcm` has SHA-256 `ffee6ae9ee5b4d29fca0bba7b19a8ce26309fbd1de7ec85202a69e61889a5cf9`. Authenticated plaintext SHA-256 `8274f3ec7af567e988a2b70110b8a9e1cfde6668a0658eb9f26d5f1ffad52192`. Independent decryption, sidecar, record digests and projected market digest passed. The encrypted decision groups retain earlier comparisons for provenance. Only the records array describes proposed additions. Keep the local vault key and sidecar protected.

All five pilot series matched 501 scheduled US sessions each. Saved Yahoo audits showed 41 dividends, no splits and no reported fund capital gains. Preserve split-basis OHLCV without dividend adjustment. Stored equity profiles corroborate NMS, USD and New York time at the endpoint. Private per-row listing, corporate actions and revision history remain unverified. Compatibility is inferred from the profiles, price overlap and adjustment checks.

Technical and combined screens passed on read-only SQL projections. Returns, volatility and drawdown matched independent calculations. Benchmark comparisons and beta remain unavailable with ETFs held. Strict observation-time filtering passed in the review helper. Current app screens use revised session history and can show data observed after a historical cutoff. Preserve the NVDA November 23 warning. Keep strict historical claims and production release blocked pending review.

78 focused tests passed including synthetic transaction, rollback, replay and drift rejection on the separate regression cluster. One upstream Starlette warning. The last full run remains 629 passed.

#### Evidence and limits

- The encrypted SEC comparison matched every price and observation on both copies. All 759 common sessions had OHLC differences at most 5.69 × 10⁻¹⁴. Preserve exact private binary values, volumes and original times. The 387 earlier private times and 372 missing overlap times stay unchanged. Retain pilot capture times in the encrypted evidence only for these overlaps. Never backdate availability or attach the pilot time to another revision.
- The 744 proposed sessions comprise 636 earlier, 60 internal and 48 later. Each equity fills 20 missing sessions from April 27 through May 22. The same gaps and November 25 endpoint remain for AMZN and TSLA. No forward filling. Preserve all 506 private-only rows.
- The original and repeat adjusted closes agreed on the repeated window. Adjacent adjusted-to-close ratios matched the cash dividend factor within 3.44 × 10⁻⁷ absolute error (diagnostic threshold 10⁻⁶). No unexplained adjustment step detected. The archived close is the provider's split-basis Close. A separate pre-split raw tape is unavailable. The review pinned the available audit files locally. The original market dump sidecar alone does not authenticate those JSON files.
- Flagged absolute daily moves above 15% on AAPL April 9, 2025, MSFT July 30, 2026 and NVDA January 27 and April 9, 2025 and November 23, 2026. NVDA +31.48% remains independently unverified. At December 18, 2026 its 21-session return was −6.4520%, drawdown −27.7673% and annualized 60-session volatility 89.1974%. Only the hypothetical five-symbol projection supported SPY and QQQ beta (3.1056 and 2.0943). Do not present these as available from the proposed candidate.
- The SQL projection used read-only common table expressions with null derived fields. SMA50 and RSI screens worked for all three equities. Annual MSFT and NVDA coverage was 50.88× and 503.42×. AAPL and trailing NVDA coverage stayed unavailable. Recompute derived indicators from session-aligned OHLCV at read time or separately approve a versioned rebuild. Legacy stored signals and rolling fields near filled gaps may disagree.
- At December 18 close the session cutoff included that candle, while all pilot timestamps came later. The strict view admitted only 645 rows then and 1,389 by December 19 05:00 UTC. Exclude unknown and later observations before computing strict historical indicators. Keep revised-history views clearly labelled. Resolve this distinction before production.
- The private review script market-audit3.py uses the prior authenticated comparison on stdin and emits sensitive plaintext only to a vault pipe. Keep it private. scripts/market_projection.py handles in-memory projection and synthetic PostgreSQL rehearsal. Projected sorted OHLCV and timestamp SHA-256 is `6f6e7c70b577c865a3791110e805a452e1151088627aa4c77e0e89a38f449415`.

### Equity rehearsal completed

December 30, 2026. The previous proposal describes the pre-insertion evidence. The isolated rehearsal supersedes its pending decision. The only additions to the restored SEC database were 248 AAPL, 248 MSFT and 248 NVDA OHLCV rows and 744 matching timestamp rows. A locked serializable rollback reproduced the original logical dump. Commit produced 2,009 prices, 1,389 observation timestamps, 620 unknown times and 10,164 financial observations. The guarded apply path recognized the final projection on replay and added zero. Preserved all conflicts and original prices, IDs, timestamps and legacy columns. The other 33 tables matched. SPY/QQQ, snapshots, news and sentiment were excluded.

Encrypted `~/.local/share/market-observatory/private-20261229/equity-reconciled-20261230.gcm` SHA-256 `c1f0233802a968404fd24e43ad61236e2b8691f88f3e3a0cd2ab3de7873638ee`. A separate cluster restored it with normalized logical dump SHA-256 `a73145d1db719992fe080dc6d33b41319a599af166a6b39b1d56c75319177111`. Both passed pg_amcheck. The earlier portable kit excludes this artifact. Protect the sidecar, manifests and key recovery material separately.

### Exact next approval

Next infrastructure window requires renewed owner authorization for supervised offline Desktop startup, restricted Engine queries and shutdown. Keep original services stopped and confirm off-device custody separately.

**Subsequent approval scope, pending prerequisites.** After owner-confirmed custody, separately authorized containment and Engine verification, and approved image pins, authorize one stored-only cutover rehearsal and switch on this host. Freeze writers and verify fresh consistent backups against the original baseline. Stop on drift or incomplete rollback materials. Create a new private network and new named PG storage outside stock-review. Restore protected roles and the authenticated equity database into an empty UTF-8 PG17.12-compatible target with vector 0.8.2 and amcheck. Verify the recorded logical digest before any target-specific grant changes, then check migration ledgers, grants, sequences, counts, market policies and application compatibility. Start only the pinned replacement API with DATA_MODE=stored, PYTHON_DOTENV_DISABLED=1, local deployment, providers disabled and outbound traffic blocked. Bind only to a verified free loopback port, proposed 127.0.0.1:18001. Verify desktop and mobile-width dashboards, denial of unauthorized access, no provider dispatch and no writes. Rehearse reverting the local endpoint and stopping the replacement without changing the old containers or volumes. Require acceptance before switching the stored-only endpoint. Keep writes gated. No original service restart, ordinary Compose startup, private .env changes, ingestion, workflow activation, mail, cleanup or deployment elsewhere. Keep transport accounting and controlled market refresh including SPY/QQQ metadata separate.

### Production readiness checklist

1. **Contain outbound traffic.** Verify effective IPv4, IPv6, DNS, proxy and forwarding restrictions on Windows, WSL and Docker or use an offline host. Check restart policies and actual Engine state before attaching workloads. Never use ordinary Compose startup for this step.
2. **Resolve image and workflow identity.** Confirm original ingest config and layer digests locally. Pin the updated API and PG17 vector images. Resolve the hashed n8n mount to the original workflow files and verify volume, configuration, key and inactive schedule state. Keep n8n stopped.
3. **Establish recovery custody.** Under separate approval freeze all writers, take consistent encrypted database, roles, volume and configuration backups and verify decryption and independent restore. Confirm separate off-device custody of archives and unlock material. Record rollback owner, window and disk headroom.
4. **Confirm the production baseline.** Compare fresh source contents, grants, sequences, counters, credentials and delivery state with the rehearsal inputs. Any drift blocks use of the rehearsed candidate. Rebuild from the new baseline under a reviewed migration and reconciliation plan if necessary. For a six-table source use the baseline preparation before revisions 1–4. Verify pgvector 0.8.2, checkpoint revision 2, corpus revision 1 and financial RAG revision 2. Never replay migrations or inserts blindly on a versioned restore.
5. **Restore and verify.** With explicit cutover authorization restore the approved candidate on new storage, verify its fingerprint, ownership, privileges and all preservation checks, then run the pinned API in stored-only mode on a restricted binding. Verify both market modes, stale states, missing benchmarks, NVDA warning, authorization and cache isolation. Keep originals intact. Switch only the API after acceptance.
6. **Keep rollback viable.** Block writes until acceptance. For any mismatch stop the new API, preserve any post-switch deltas, restore the prior connection and pinned images under containment, verify the original fingerprint and reconcile any intervening writes before reopening. See the detailed rollback steps below.
7. **Gate refresh separately.** Before any live activity enforce physical dispatch accounting on ordinary ingestion, including redirects, cookie/crumb requests, retries and failures. Reconcile spent allowances, reserve atomically, cap requests, serialize workers and test fail-closed behavior offline. Use a separately authorized bounded market refresh to verify SPY/QQQ listing, currency, calendar, adjustment and revision metadata. Keep beta and relative returns unavailable until valid common windows exist. Verify one manual refresh, gaps and watermarks before considering schedules. Provider stages, n8n activation and Gmail each require separate approval.

## Pilot comparison rules

The rules below govern the frozen comparison and any future separately approved phases. The observed results above supersede the initial estimates.

| Domain | Known inputs and matching rules | Disposition |
| --- | --- | --- |
| Market | Private 1,265 prices and 645 observation timestamps. Pilot 2,505 market observations. Match listing, ticker, exchange session, currency and price adjustment basis. Compare OHLCV, source revision and time first observed. | Skip identical facts. Quarantine disagreements including unresolved NVDA sessions. A missing private timestamp on 620 prices is unknown. Never backdate a later pilot observation. Preserve private prices and calculate indicators separately after any reviewed import. |
| Structured financials | Private structured tables absent at source. Pilot 10,164 observations including 62 nonoperating interest facts. Check CIK, accession, filing form, taxonomy, concept, tag, unit, fiscal context, start/end, value, source hash and observation ID. | Preserve amendments as separate versions. Flag equal IDs with different payloads and same-context competing values. Respect accepted_at, available_at, filing chronology and retrieval time. Do not sum alternative interest tags. Keep unresolved NVDA TTM values withheld. |
| Filings and vectors | Six documents, 930 chunks and embeddings. Match accession, canonical document digest, parser and section boundaries, chunk offsets, embedding model, dimension and corpus manifest. | Verify rights and lineage, preserve original document dates and rebuild incompatible indexes offline. Reject orphaned vectors or incomplete corpora. |
| Valuation | Three saved snapshots. Compare issuer, currency, quote time, exchange session, retrieval timestamp, provider and basis. | Retain only as dated evidence under applicable retention rules. No current quote or historical eligibility inferred from archive presence. |
| News and sentiment | Pilot 27 news facts and 27 classifications. Private 19 legacy news cache entries, two usage records and 30 research cache entries. Match canonical URL, publisher, content hash, publication and observation times, model and methodology version. | Cache entries do not establish normalized facts. Do not import pilot caches, expired content, budgets or delivery state. Recompute only approved derived labels offline. |
| Private state | One existing alert delivery. No private portfolio or research checkpoint tables at the frozen source. | Never transfer pilot watchlists, identities, execution state, secrets, portfolios, leases or provider counters. Preserve any newly discovered private records and halt for review. |

For each source retain archive digest, table, native ID, immutable payload hash, provider, original units, time zone, publication, retrieval, availability and revision metadata. Preserve missing values. Match identity before comparing canonical typed values. Equal identity and payload is a duplicate. Equal ID with different content is a hard conflict. Distinct revisions are separate candidates only when their lineage is established. Quarantine ambiguous mappings, currency or split-basis changes, differing prices, revised SEC contexts, hash mismatches and unsupported rights. Never select a winner by import order. Treat a valid but absent record as a proposed addition only. Keep missing historical observation or availability times ineligible for strict as-of analysis. At each cutoff require all applicable evidence times to be known and no later than the cutoff. Select the latest eligible revision without leaking later corrections. Report the 620 private timestamp gaps independently of price matches. Retain both provenance trails and count every input exactly once by disposition. Require a signed-off manifest with input digests, pre/post counts, unit and cutoff checks, a dry-run delta and zero changes on replay.

## Rollback and required artifacts

1. Stop new writers and block external transport. Capture encrypted post-switch deltas and role state before reverting. Do not discard new portfolio transactions or acknowledgments. If any writes occurred, approve a reconciliation and replay plan before reopening.
2. Identify the last accepted frozen snapshot. Locate the private B and K paths in the handoff. Verify the SHA-256 sidecars and recorded digests, then authenticate each GCM envelope with the Windows account's recovered archive key. Keep role SQL, credentials and config in protected streams. Confirm n8n-config.dpapi unwraps separately. Stop on any failure.
3. For the tested logical recovery, provision an empty isolated PG17.12 cluster with UTF8, en_US.utf8 and a different bootstrap administrator. With the matching clients, restore roles17.gcm via psql with ON_ERROR_STOP, create stock_db from template0 with the original role as owner, then stream source17.gcm to pg_restore with --exit-on-error and --single-transaction. Preserve ownership and ACLs. Verify role attributes, the six table definitions and counts, sequences and a full normalized dump fingerprint. The upgraded17 archive is for reproducing the upgraded candidate.
4. For cold recovery, extract postgres.gcm into new empty storage preserving numeric ownership, modes and WAL. Confirm the target has no running owner before saving aside any copied stale PID. Start only the approved isolated copy with matching binaries and inspect WAL replay and checkpoint logs. No WAL reset, filesystem repair or source PID change.
5. Extract n8n.gcm and the separate n8n-config.dpapi tar under the same restored data root. Verify numeric ownership, SQLite integrity, three inactive workflows, original credential references and key compatibility offline. Restore authorized container settings from config.gcm only after validating image and bind identities. Keep schedules and mail off.
6. Under rollback authorization select the untouched frozen source or a verified independent restore, restore the prior application configuration and pinned images with outbound traffic blocked, then check private access and counts before reopening. Never run reverse migrations on the original. Keep the failed candidate and evidence for review.
