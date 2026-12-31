#!/bin/sh
set -eu
umask 077
if [ ! -s /srv/keys/research ]; then
  python -c "import secrets; open('/srv/keys/research','x').write(secrets.token_hex(32))"
fi
RESEARCH_API_KEY="$(cat /srv/keys/research)"
export RESEARCH_API_KEY
exec python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
