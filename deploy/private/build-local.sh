#!/usr/bin/env bash
# Run from Ubuntu with Docker Desktop integration. Send only reviewed inputs.
set -euo pipefail
cd "$(dirname "$0")/../.."
root="$HOME/.local/share/market-observatory"
pg="$root/private-20261229/runtime/usr"
pilot="$root/pilot-20261218"
test "$(docker image inspect -f '{{.Id}}' postgres:17)" = sha256:87c8b42f423b45d5247e6aa8fdb2e7762fec164c68a50fe3eb07e7bfcaf4dbcf
test "$(docker image inspect -f '{{.Id}}' market-fictional-optional:20261211)" = sha256:6ae05dfc0da64d05f3978733d4672d5f7314d166b4a000a58575b4d79ec52f79
sha256sum --quiet -c deploy/private/inputs.sha256
sha256sum --quiet -c - <<EOF
3530b96b5ef6a0f2e8f4b007ff855d59e53f1bd4728aafc4bb44ed871e98186e  $pg/lib/postgresql/17/lib/vector.so
7fb5bb279ef83bf9204bfac7405bb5c9a05e49f5ac7d64d1eb4464d103b80f32  $pg/share/postgresql/17/extension/vector--0.8.2.sql
83de3012aafd63cd0d3cb3f179b6c7d4f709ed0bbb0f0b1ae3f8789b0b6e6b53  $pg/share/postgresql/17/extension/vector.control
EOF
if ! docker image inspect observatory-private-postgres:17.12-vector0.8.2 >/dev/null 2>&1; then
tar -cf - -C deploy/private postgres.Dockerfile -C "$pg/lib/postgresql/17/lib" vector.so \
  -C "$pg/share/postgresql/17/extension" vector.control vector--0.8.2.sql |
  docker build --network none --pull=false -f postgres.Dockerfile -t observatory-private-postgres:17.12-vector0.8.2 -
fi
python3 - "$pilot" <<'PY' | docker build --network none --pull=false -f api.Dockerfile -t observatory-private-api:equity-20261230-stored -
import hashlib, io, json, sys, tarfile
from pathlib import Path
with tarfile.open(fileobj=sys.stdout.buffer, mode='w|') as out:
    def add(path, name, pin=None):
        data = Path(path).read_bytes()
        if pin and hashlib.sha256(data).hexdigest() != pin:
            raise ValueError(name)
        if name == 'start.sh':
            data = data.replace(b'\r\n', b'\n')
        entry = tarfile.TarInfo(name)
        entry.size = len(data)
        out.addfile(entry, io.BytesIO(data))
    for name in ['api.Dockerfile','start.sh']:
        add('deploy/private/'+name,name)
    for line in Path('deploy/private/inputs.sha256').read_text().splitlines():
        pin, name = line.split('  ',1)
        if name.startswith('backend/'):
            add(name,name,pin)
    for domain,folder,target in [('filings','bge','bge-small'),('sentiment','sentiment','financial-tone')]:
        manifest = json.loads(Path('backend',domain,'model_manifest.json').read_text())
        for name, spec in manifest['artifacts'].items():
            add(Path(sys.argv[1],folder,name), 'models/'+target+'/'+name, spec['sha256'])
PY
