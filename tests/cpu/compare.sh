#!/bin/bash
# Same machine, same kernel: Fedora 45's programs (what Ajar ships) against
# Ubuntu 26.04's, in containers, taking turns 3 times so that a slow moment
# on the machine hits both. Prints one JSON line per measurement.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
podman pull -q registry.fedoraproject.org/fedora:45 docker.io/library/ubuntu:26.04 >/dev/null
podman build -q -t cpu-fedora -f - . <<'C' >/dev/null
FROM registry.fedoraproject.org/fedora:45
RUN dnf5 -y -q install python3 7zip && (dnf5 -y -q install python3.14 || true)
C
podman build -q -t cpu-ubuntu -f - . <<'C' >/dev/null
FROM docker.io/library/ubuntu:26.04
RUN apt-get update -q && apt-get install -y -q python3 7zip >/dev/null
C
run() {  # image name
  podman run --rm -v "$here/bench:/b:ro,z" "$1" bash -c '
    Z=$(command -v 7zz || command -v 7z)
    z=$($Z b 2>&1 | tail -1); v=$($Z | grep -o "7-Zip [0-9.]*" | head -1)
    p=$(python3 /b/pybench.py)
    p14=null; command -v python3.14 >/dev/null && [ "$(python3 -c "import sys;print(sys.version_info[:2])")" != "(3, 14)" ] && p14=$(python3.14 /b/pybench.py)
    echo "{\"os\": \"'"$2"'\", \"zip\": \"$z\", \"zip_version\": \"$v\", \"py\": $p, \"py314\": $p14}"'
}
for i in 1 2 3; do run cpu-fedora fedora45; run cpu-ubuntu ubuntu2604; done
