#!/usr/bin/env bash
# Optional native Linux verification fallback; installs ONLY to a new /tmp prefix.
set -euo pipefail
prefix=$(realpath -m "${1:?Supply a new installation prefix under /tmp}")
case "$prefix" in /tmp/*) ;; *) echo 'Installation prefix must be under /tmp' >&2; exit 1;; esac
if [ -e "$prefix" ]; then echo 'Refusing to overwrite an existing prefix' >&2; exit 1; fi
work=$(mktemp -d /tmp/market-pgvector-build.XXXXXX)
trap 'echo "Build files/logs retained at $work" >&2' EXIT
cd "$work"
# Download/extract build tools without installing or updating system packages.
apt-get download bison flex > packages.log 2>&1
for package in ./*.deb; do dpkg-deb -x "$package" tools; done
export PATH="$work/tools/usr/bin:$PATH"
export BISON_PKGDATADIR="$work/tools/usr/share/bison"
curl --fail --location --max-time 120 https://ftp.postgresql.org/pub/source/v17.10/postgresql-17.10.tar.bz2 -o postgresql.tar.bz2
echo '078a03516dcdbdb705fecaf415ea3d13a956c589e46f09fed68a06fb00598c90  postgresql.tar.bz2' | sha256sum --check
tar -xjf postgresql.tar.bz2
cd postgresql-17.10
./configure --prefix="$prefix" --without-icu > ../configure.log 2>&1
make -j4 > ../make.log 2>&1
make install > ../install.log 2>&1
cd ..
curl --fail --location --max-time 120 https://codeload.github.com/pgvector/pgvector/tar.gz/refs/tags/v0.8.2 -o pgvector.tar.gz
echo '69f4019389af05dc1c9548deb8628e62878e6e207c03907f2b8af2016472cdaa  pgvector.tar.gz' | sha256sum --check
tar -xzf pgvector.tar.gz
cd pgvector-0.8.2
make -j4 PG_CONFIG="$prefix/bin/pg_config" OPTFLAGS='' > ../vector-make.log 2>&1
make PG_CONFIG="$prefix/bin/pg_config" install > ../vector-install.log 2>&1
echo "PostgreSQL 17.10 / pgvector 0.8.2 installed at $prefix; no cluster started"
