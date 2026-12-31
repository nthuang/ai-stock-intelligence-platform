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

## Next steps in order

1. Separately approve one bounded market refresh before scheduling anything. Use a dedicated writer with a single lock, one logical fetch per approved symbol, an enforced transport budget counting cookies, redirects and retries, and stop on rate limits. Verify completed sessions, action basis and observation times. Hold SPY and QQQ until the refresh verifies their metadata. Only then consider one scheduled refresh after close. The current API stays read-only.
2. Enable on-demand research separately with user-supplied credentials, a call cap and no background model execution.
3. Preserve n8n's SQLite data, configuration key and workflow IDs. Review an inactive workflow copy, verify recipients and deduplication with mocked delivery, then seek separate Gmail and schedule approval.
4. Use the [fictional demo plan](../../docs/fictional-public-demo.md) with a distinct project, empty database and no private inputs. Never publish this private API, image, key or volume.
