# December 30 infrastructure and custody preflight

**Docker stays stopped at the owner's request.** No administrator action is needed now. This supersedes the earlier conditional startup permission. No firewall, network, source, service, volume, workflow or key changes were made. Local checks passed where stated below. Live Engine verification and independent custody remain open.

## Administrator procedure for a later supervised window

Use the local console. Disconnecting this PC will interrupt remote tools and the chat. Wait until an administrator can work locally. Do not reconnect until Desktop and the Engine are confirmed stopped and WSL networking has been checked. Do not use this procedure over remote access.

1. Save work. Disconnect VPNs including third-party clients. Unplug Ethernet, USB networking, cellular modems, docks and tethering. Turn off cellular, Bluetooth networking, mobile hotspot and automatic reconnection. Check other VMs, external switches, bridged interfaces, Internet Connection Sharing, proxies and adapters passed through to guests. No other guest or LAN peer may provide an uplink. Leave WSL and Hyper-V internal switches intact. Physical isolation works for both IP families only while **every** path out of the host stays disconnected.
2. In administrator PowerShell, run the following locally. The first block is read-only. The observed Wi-Fi adapter was Intel AX211 at index 8. Recheck its identity because indices change.

```powershell
Get-NetAdapter -IncludeHidden | Where-Object Status -eq Up |
    Format-Table ifIndex,Name,HardwareInterface,InterfaceDescription
Get-NetRoute -PolicyStore ActiveStore -AddressFamily IPv4,IPv6 |
    Format-Table InterfaceAlias,DestinationPrefix,NextHop
Get-VpnConnection | Select-Object ConnectionStatus
Get-VpnConnection -AllUserConnection | Select-Object ConnectionStatus
Get-NetFirewallProfile -PolicyStore ActiveStore | Format-Table Name,Enabled,DefaultOutboundAction
Get-NetFirewallHyperVVMSetting -PolicyStore ActiveStore | Format-Table Enabled,DefaultOutboundAction
Get-NetAdapter -Physical | Format-Table ifIndex,Name,Status,InterfaceDescription
```

3. If Wi-Fi is still the active AX211 uplink, disable **only that adapter**. This makes the PC offline, including this session. Keep the same PowerShell window open. These steps do not modify any firewall profile or rule.

```powershell
$wifi = Get-NetAdapter -Name 'Wi-Fi' -ErrorAction Stop
if ($wifi.InterfaceDescription -notlike '*AX211*' -or $wifi.Status -ne 'Up') { throw 'Recheck Wi-Fi identity and state' }
$wifi | Disable-NetAdapter -Confirm:$false -ErrorAction Stop
Get-NetAdapter -Physical | Where-Object Status -eq Up
Get-NetAdapter -IncludeHidden | Where-Object Status -eq Up | Format-Table ifIndex,Name,InterfaceDescription
Get-NetRoute -PolicyStore ActiveStore -AddressFamily IPv4,IPv6 |
    Format-Table InterfaceAlias,DestinationPrefix,NextHop
wsl.exe -d Ubuntu -- ip -4 route show table all
wsl.exe -d Ubuntu -- ip -6 route show table all
```

Require no connected physical adapter, VPN, external switch, routed tunnel or usable off-host route, including split routes and IPv6. Account for VirtualBox Host-Only Ethernet 3, Hyper-V Default Switch and WSL. Ubuntu may still have a default route into the isolated Windows NAT. Verify its next hop remains confined to the host. If any path is unclear, stop. DNS failure and a missing default route alone prove nothing. No outbound probe is necessary.

4. **Only following a new explicit startup approval**, recheck cold restart policies, Desktop auto-start features and containment. Require no auto-start for original services. Use the usual Windows account for Desktop. Do not launch a project, the original containers or a test container. Under supervision use `docker desktop start` only after the above gates. Repeat the route checks after Desktop creates its adapters. Inspect only the local named pipe context. Stop at any unexpected state. Do not print unfiltered environment, credentials or inspect JSON.

```powershell
$endpoint = docker context inspect desktop-linux --format '{{.Endpoints.docker.Host}}'
if ($LASTEXITCODE -ne 0 -or $endpoint -ne 'npipe:////./pipe/dockerDesktopLinuxEngine') { throw 'Unexpected context' }
docker --context desktop-linux ps -a --filter label=com.docker.compose.project=stock-review --format '{{.Names}} {{.State}} {{.ID}}'
docker --context desktop-linux inspect --format '{{.Name}} {{.State.Status}} {{.HostConfig.RestartPolicy.Name}} {{.Image}}' stock-review-postgres-1 stock-review-api-1 stock-review-ingest-1 stock-review-n8n-1
docker --context desktop-linux image inspect --format '{{.Id}} {{.RepoDigests}}' sha256:235d4a8bee0aefb5a513fb2d236c8c9a3449052c20cbcde618c37745cc3c2bee
docker --context desktop-linux volume inspect --format '{{.Name}} {{.Driver}}' stock-review_postgres_data stock-review_n8n_data
docker --context desktop-linux network inspect --format '{{.Name}} {{.Driver}}' stock-review_default
docker --context desktop-linux system df -v
```

Expect four original IDs with exited state and policy `no`. Check image IDs against the table below, including local tags if the ingest digest lookup fails. Review shared vs unique sizes locally. Keep outputs private. Do not pull, prune, recreate or start any application. Quit Desktop with `docker desktop stop` if started under later approval. Verify no Desktop backend process, Engine pipe or running docker-desktop distribution. If shutdown fails stay offline. Only after verification restore the adapter disabled by this procedure with `Enable-NetAdapter -Name $wifi.Name -Confirm:$false` in the same admin window. Restore only the prior physical connections and VPN state.

## Verified offline inventory

The local process lacked administrator privileges. Windows Domain, Private, Public and Hyper-V policies allowed outbound traffic by default. Wi-Fi carried the default IPv4 route. Ubuntu had an IPv4 default via eth0 and no IPv6 default. No Docker backend, local Engine pipe or running Desktop WSL distribution was found. No live Engine event, cache, writable-layer, restart or reclaimable-byte result is claimed. The Docker data VHDX remained 69,643,272,192 bytes (64.86 GiB), last written December 29 07:16:06 UTC.

The read-only VHDX inspection matched all eight saved container/host configs and all four original containers stopped with restart policy no. It matched stock-review_postgres_data at /var/lib/postgresql/data (1,330 entries) and stock-review_n8n_data at /home/node/.n8n (nine entries plus independently protected config). No API or ingest volume. The project is stock-review, network stock-review_default. The earlier loopback bindings were 15432, 18000 and 5678 respectively for PostgreSQL, API and n8n.

| Resource | OCI index SHA-256 | Linux amd64 manifest SHA-256 |
|---|---|---|
| postgres:17, PG 17.12 | 87c8b42f423b45d5247e6aa8fdb2e7762fec164c68a50fe3eb07e7bfcaf4dbcf | e711be2c7ff64c9eb8883fc87571621be6caa2f943d825a49e5d20ac5b0221d7 |
| stock-review-api, original rollback build | 79b1870866bdd3ad8cb41eb9c380d4b5f0fd4cf04d51451b67ea765287a5a44a | df5730d0abe0f8889fb6c4ee3e79a8b2b1cf47881825a6138f283931e71c53c6 |
| docker.n8n.io/n8nio/n8n:2.49.5 | c349b24d6e242b4ea14d75e6f1a90c50e348cf4b1c4512b4a0a50219ead6533d | cbfb9e50b10521a9cdc94147e570df9051a885e5a8b08bc540f5e51df5a85e1f |
| stock-review-ingest | 235d4a8bee0aefb5a513fb2d236c8c9a3449052c20cbcde618c37745cc3c2bee | Recorded index absent from the cold content store. No reproducible image confirmed. Preserve its stopped container and snapshots. |
| pgvector/pgvector:0.8.2-pg17-bookworm, PG **17.10** | feb68f4f15446397d8cac7f4fe48fe4586de83160d1fc48b46283312d1a33966 | e04af45eb526378554a24ed05b37d9ea56fd623feca9adf264d4f47d875c9a93 |

Verified 67 distinct configuration and layer objects for the four available indexes. Local content does not guarantee Engine launchability. The original plain PG image lacks vector. The rehearsed filesystem pairs 17.12 with vector 0.8.2. The available vector image alone falls short of that patch baseline. Require an approved, pinned PG17.12-compatible image supporting vector 0.8.2 and amcheck and a separately pinned upgraded API before cutover. No image build, export or download occurred.

**Workflow source resolved offline.** The exact Compose working directory plus `/automation/n8n_workflow.json` yielded the saved Ubuntu bind alias SHA-256 `93fc6086a97fa9c076fce198208e10c69534a4740e22c4b99656561db0cd91e0`. The source is `/mnt/c/users/Nathan Huang/ai-stock-intelligence-platform/automation/n8n_workflow.json` mounted read-only at `/workflows/ai-stock.json`. Current file SHA-256 `30a54e3e8580910cd2f451db62b7ccca7472930f12edf97f238a562a66c77b13` differs from the original API image template `120e590bebf620be0aba2c20ca11140a761e933cc00e0a12a1df7f29c00d4bad`. Neither proves the exact bytes read by n8n at last runtime. Preserve the SQLite volume and separate key-backed config. Never substitute a template for the three saved inactive workflows.

## Candidate freeze

Verified encrypted candidate and normalized fingerprint in [the proposal](private-cutover-proposal.md#equity-rehearsal-completed) using authenticated in-memory decryption and PG17.12 pg_restore output with random restriction markers removed. No database restore or server startup. The 35-table archive already has application revisions 1–4, checkpoint schema 2, SEC corpus 1, financial RAG 2, watchlist and price_history_state. The six/eight-table guard in scripts/prepare_private_baseline.py would reject this versioned destination. Use it only when rebuilding a separately approved unversioned source. Preserve original roles, ACLs, sequence and extension dependencies.

The [224-file inventory](candidate-20261230.sha256) pins current application/build inputs, test files, fixed data and reference Compose files. Its SHA-256 is `5138bcadecdf4669e502f35a870794d30e66c0a67ecb21d8714666e3a5974956`. Check from the same checkout in Ubuntu with `sha256sum --quiet -c docs/candidate-20261230.sha256` and review new files before building. This is a fingerprint, not an immutable source archive. Git HEAD alone omits working changes. Use Dockerfile with INSTALL_EMBEDDINGS=true, all three requirements lock files, and the reviewed runtime sources. Treat docker-compose.yml, docker-compose.rag.yml and docker-compose.sentiment.yml as references only. Ordinary startup chains migration and ingestion. A separately reviewed stored-only launch definition is needed.

Eight assets matched backend/filings/model_manifest.json and backend/sentiment/model_manifest.json. Under `~/.local/share/market-observatory/pilot-20261218` mount bge read-only at /models/bge-small (BAAI/bge-small-en-v1.5 revision 5c38ec7c405ec4b44b94cc5a9bb96e735b38267a) and sentiment at /models/financial-tone (Xenova/distilroberta-finetuned-financial-news-sentiment-analysis revision e6953e30167c7fc3d1ad62f3df31617dd712fbc1). Each needs config.json, tokenizer.json and tokenizer_config.json plus onnx/model.onnx for BGE or onnx/model_quantized.onnx for sentiment. Sentiment remains optional and inactive. Do not download on startup.

## Owner custody steps

**Pending owner confirmation.** The staged package and the separate n8n config passed local authentication. The original portable reader inventories the original six recovery archives and test fixture. It does not enumerate the subsequent equity and SEC archives or their manifests. The [supplemental checker](verify-recovery-supplement.py) verified all four additional envelopes in memory using the same portable package locally. It does not write plaintext or perform a restore. The combined archive set is about 31 MiB. Preserve the original reader unchanged.

Follow the [original custody procedure](private-cutover-proposal.md#portable-recovery-and-custody) with these additions. Use the Windows account that staged the package. Use two trusted encrypted devices under separate custody. Keep the archive device free of the unlock file. Verify drive letters, physical identities and encryption with the owner before copying. A directory on C:, two partitions of one device or a synced location is insufficient. No external device was verified in this session.

1. With only the archive device attached, open Ubuntu in the repository. Replace /mnt/d with the verified mount of that encrypted device. Run `findmnt -T /mnt/d` first and ensure it identifies the expected device. Stop on any mismatch. The following block requires a mount and creates a new directory exclusively.

```bash
(
set -euo pipefail
umask 077
B="$HOME/.local/share/market-observatory/private-20261229"
mountpoint -q /mnt/d
A=/mnt/d/observatory-20261230
mkdir "$A"
cp "$B/portable.py" docs/verify-recovery-supplement.py "$A/"
for name in portable portable-test postgres n8n config source17 roles17 upgraded17 sec-proposal sec-reconciled-20261230 market-proposal-20261230 equity-reconciled-20261230
do
  cp "$B/$name.gcm" "$B/$name.gcm.sha256" "$A/"
done
cd "$A"
sha256sum -c ./*.sha256
sha256sum portable.py verify-recovery-supplement.py
)
```

Verify both script hashes against this document and the original proposal before running them. Supplemental checker SHA-256 `ef4e84595fe8a3da888f3a7dfe93bcbafba216ca891eb58980e06db437c67e0f`. Eject the archive device. Never copy the working cluster, raw configuration, .env or the key staging directory with the archives.

2. With the separate unlock device mounted, verify its mount and encryption independently. Replace /mnt/e with that device. The export command requires a new file. Keep the existing Windows account and DPAPI material available until independent recovery is confirmed.

```bash
(
set -euo pipefail
export B="$HOME/.local/share/market-observatory/private-20261229"
export K="$HOME/.local/state/market-observatory/keys-20261229"
umask 077
ulimit -c 0
findmnt -T /mnt/e
mountpoint -q /mnt/e
/usr/bin/python3 -B "$B/export-key.py" /mnt/e/observatory-recovery.bin
)
```

3. On a different offline Linux computer with Python 3 and cryptography already installed, temporarily mount both devices. Replace the paths with verified mounts and recheck all sidecars and both script hashes. Run the original reader first and then the supplemental checker.

```bash
(
set -euo pipefail
ulimit -c 0
cd /archive/observatory-20261230
sha256sum -c ./*.sha256
python3 -IB portable.py /keys/observatory-recovery.bin
python3 -IB verify-recovery-supplement.py . /keys/observatory-recovery.bin
)
```

Expect both authentication success messages. The portable envelope carries the separately protected n8n recovery config. Retain it alongside the n8n archive, container configuration and exact reader. Keep encrypted n8n storage and its original encryption key paired during an approved recovery. Recheck inactive workflow IDs and credential references without activating or refreshing anything. The test proves independent decryption, not a live n8n restart.

4. Unmount and separate the devices. Confirm only that the encrypted materials and unlock file are separately secured and both independent checks passed, with date and custodian. Do not share any files, key bytes, credential values or screenshots of secrets. Keep custody open until this confirmation.
