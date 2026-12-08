#!/usr/bin/env bash
# Installs the ps2dev toolchain (gcc, ps2sdk, gsKit) into /opt/ps2. FIRST uses the copy saved in git (tools/cache/ps2, 2 parts, ~179 MB);
# only if it is missing downloads the third-party release (resumes dropped connections). No need to ask the owner: this was approved.
set -euo pipefail
R=$(cd "$(dirname "$0")/../.." && pwd)
mkdir -p /opt/ps2
if ls "$R"/tools/cache/ps2/ps2dev-toolchain.tar.xz.part* >/dev/null 2>&1; then
  (cd "$R/tools/cache" && sha256sum -c SHA256SUMS-cache.txt --ignore-missing --quiet)
  cat "$R"/tools/cache/ps2/ps2dev-toolchain.tar.xz.part* | tar xJ -C /opt/ps2
  exit 0
fi
U=https://github.com/ps2dev/ps2dev/releases/download/latest/ps2dev-ubuntu-latest.tar.gz
T=$(mktemp -d)
for i in 1 2 3 4 5 6; do curl -sSfL -C - -o "$T/ps2dev.tar.gz" $U && break; sleep 5; done
mkdir -p "$T/x" && tar xzf "$T/ps2dev.tar.gz" -C "$T/x" && cp -a "$T"/x/ps2dev/. /opt/ps2/
sha256sum "$T/ps2dev.tar.gz"
